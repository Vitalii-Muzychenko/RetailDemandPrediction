"""
Train global_xgb_model.pkl and global_lgbm_model.pkl on a fully
feature-engineered version of your own CSV data (Date, Product,
Category, Sales, Price) — including per-product lag/rolling-window
sales features, calendar features, price features, and product/category
encodings.

The exact same feature logic lives in app/feature_engineering.py and is
reused at inference time by app/routers/forecast.py, so what the model
sees in training matches what it sees in production.

Usage (run from backend/, with your venv active):
    python train_models.py path\\to\\data.csv

Produces, inside app/models/:
    global_lgbm_model.pkl
    global_xgb_model.pkl
    feature_metadata.pkl   (category encodings + price baselines)
"""

import sys
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

from lightgbm import LGBMRegressor
from xgboost import XGBRegressor

from app.feature_engineering import FEATURE_COLUMNS, LAG_PERIODS, ROLLING_WINDOWS


def build_training_table(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, dict]:
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values(["Product", "Date"]).reset_index(drop=True)

    # ── Calendar features ───────────────────────────────────────────────
    df["day_of_week"]  = df["Date"].dt.weekday
    df["day_of_month"] = df["Date"].dt.day
    df["month"]        = df["Date"].dt.month
    df["year"]         = df["Date"].dt.year
    df["quarter"]      = (df["Date"].dt.month - 1) // 3 + 1
    df["is_weekend"]   = (df["Date"].dt.weekday >= 5).astype(int)
    df["week_of_year"] = df["Date"].dt.isocalendar().week.astype(int)

    # ── Trend ────────────────────────────────────────────────────────────
    min_date_ts = df["Date"].min()
    df["timestep"]  = (df["Date"] - min_date_ts).dt.days
    df["log_trend"] = np.log1p(df["timestep"].clip(lower=0))

    # ── Lag / rolling sales features, computed per product ─────────────
    for p in LAG_PERIODS:
        df[f"lag_{p}"] = df.groupby("Product")["Sales"].shift(p)

    for w in ROLLING_WINDOWS:
        df[f"roll_mean_{w}"] = df.groupby("Product")["Sales"].transform(
            lambda s: s.shift(1).rolling(w).mean()
        )
        df[f"roll_std_{w}"] = df.groupby("Product")["Sales"].transform(
            lambda s: s.shift(1).rolling(w).std()
        )

    lag_roll_cols = (
        [f"lag_{p}" for p in LAG_PERIODS]
        + [f"roll_mean_{w}" for w in ROLLING_WINDOWS]
        + [f"roll_std_{w}" for w in ROLLING_WINDOWS]
    )
    df[lag_roll_cols] = df[lag_roll_cols].fillna(0)

    # ── Price features ──────────────────────────────────────────────────
    product_price_mean = df.groupby("Product")["Price"].mean().to_dict()
    df["price"] = df["Price"].astype(float)
    df["price_log"] = np.log1p(df["Price"].clip(lower=0))
    df["price_vs_mean"] = df.apply(
        lambda r: (r["Price"] / product_price_mean[r["Product"]])
        if product_price_mean.get(r["Product"])
        else 1.0,
        axis=1,
    )

    # ── Product / category encoding ─────────────────────────────────────
    products = sorted(df["Product"].unique().tolist())
    categories = sorted(df["Category"].unique().tolist())
    df["product_code"] = df["Product"].apply(lambda p: products.index(p))
    df["category_code"] = df["Category"].apply(lambda c: categories.index(c))

    metadata = {
        "min_date": min_date_ts.date(),
        "products": products,
        "categories": categories,
        "product_price_mean": product_price_mean,
    }

    X = df[FEATURE_COLUMNS].astype(float)
    y = df["Sales"].astype(float)

    # Keep Date around for a clean time-based split
    X = X.assign(_Date=df["Date"].values)

    return X, y, metadata


def main():
    if len(sys.argv) < 2:
        print("Usage: python train_models.py path\\to\\data.csv")
        sys.exit(1)

    data_path = Path(sys.argv[1])
    df = pd.read_csv(data_path)

    required = {"Date", "Product", "Category", "Sales", "Price"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")

    X, y, metadata = build_training_table(df)

    # Time-based split: sort by date, last 20% as test
    order = X["_Date"].argsort()
    X = X.iloc[order].drop(columns="_Date").reset_index(drop=True)
    y = y.iloc[order].reset_index(drop=True)

    split = int(len(X) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]

    print(f"Total rows: {len(X)}  (train: {len(X_train)}, test: {len(X_test)})")
    print(f"Feature columns ({len(FEATURE_COLUMNS)}): {FEATURE_COLUMNS}")
    print(f"Products ({len(metadata['products'])}): {metadata['products']}")
    print(f"Categories ({len(metadata['categories'])}): {metadata['categories']}")

    # ── LightGBM ─────────────────────────────────────────────────────────
    lgbm = LGBMRegressor(
        n_estimators=300,
        learning_rate=0.05,
        num_leaves=31,
        random_state=42,
    )
    lgbm.fit(X_train, y_train)
    lgbm_preds = lgbm.predict(X_test)
    print("\n=== LightGBM ===")
    print(f"MAE : {mean_absolute_error(y_test, lgbm_preds):.2f}")
    print(f"RMSE: {np.sqrt(mean_squared_error(y_test, lgbm_preds)):.2f}")

    # ── XGBoost ──────────────────────────────────────────────────────────
    xgb = XGBRegressor(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=6,
        random_state=42,
    )
    xgb.fit(X_train, y_train)
    xgb_preds = xgb.predict(X_test)
    print("\n=== XGBoost ===")
    print(f"MAE : {mean_absolute_error(y_test, xgb_preds):.2f}")
    print(f"RMSE: {np.sqrt(mean_squared_error(y_test, xgb_preds)):.2f}")

    # ── Save models + metadata ──────────────────────────────────────────
    out_dir = Path("app/models")
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "global_lgbm_model.pkl", "wb") as f:
        pickle.dump(lgbm, f)
    with open(out_dir / "global_xgb_model.pkl", "wb") as f:
        pickle.dump(xgb, f)
    with open(out_dir / "feature_metadata.pkl", "wb") as f:
        pickle.dump(metadata, f)

    print(f"\nSaved to {out_dir}/:")
    print("  global_lgbm_model.pkl")
    print("  global_xgb_model.pkl")
    print("  feature_metadata.pkl")


if __name__ == "__main__":
    main()
