"""
Train global_xgb_model.pkl and global_lgbm_model.pkl using exactly the
6 calendar features that backend/app/routers/forecast.py's
_make_features() computes:

    day_of_week, day_of_month, month, week_of_year, quarter, is_weekend

This keeps the backend code unchanged — it just needs valid .pkl files
in app/models/ that expect 6 features in this exact order.

Usage:
    python train_global_models.py path/to/data.csv

The CSV must have columns: Date, Product, Category, Sales, Price
(the same format your app exports/uploads).
"""

import sys
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

from lightgbm import LGBMRegressor
from xgboost import XGBRegressor

# Must match the order in backend/app/routers/forecast.py _make_features()
FEATURE_COLUMNS = [
    "day_of_week",
    "day_of_month",
    "month",
    "week_of_year",
    "quarter",
    "is_weekend",
]


def make_features(dates: pd.Series) -> pd.DataFrame:
    """Build the 6 calendar features from a datetime Series, matching
    _make_features() in forecast.py exactly (including column order)."""
    d = pd.to_datetime(dates)
    return pd.DataFrame({
        "day_of_week":  d.dt.weekday,
        "day_of_month": d.dt.day,
        "month":        d.dt.month,
        "week_of_year": d.dt.isocalendar().week.astype(int),
        "quarter":      ((d.dt.month - 1) // 3 + 1),
        "is_weekend":   (d.dt.weekday >= 5).astype(int),
    })[FEATURE_COLUMNS]


def main():
    if len(sys.argv) < 2:
        print("Usage: python train_global_models.py path/to/data.csv")
        sys.exit(1)

    data_path = Path(sys.argv[1])
    df = pd.read_csv(data_path)

    required = {"Date", "Product", "Category", "Sales", "Price"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")

    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").reset_index(drop=True)

    X = make_features(df["Date"])
    y = df["Sales"].astype(float)

    # Time-based split: last 20% as a held-out test set
    split = int(len(df) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]

    print(f"Training rows: {len(X_train)}, test rows: {len(X_test)}")
    print(f"Feature columns ({len(FEATURE_COLUMNS)}): {FEATURE_COLUMNS}")

    # ── LightGBM ──────────────────────────────────────────────────────────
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

    # ── XGBoost ───────────────────────────────────────────────────────────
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

    # ── Save models ──────────────────────────────────────────────────────
    out_dir = Path("app/models")
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "lgbm_model_new.pkl", "wb") as f:
        pickle.dump(lgbm, f)
    with open(out_dir / "xgb_model_new.pkl", "wb") as f:
        pickle.dump(xgb, f)

    print(f"\nSaved models to {out_dir}/lgbm_model_new.pkl and {out_dir}/xgb_model_new.pkl")


if __name__ == "__main__":
    main()