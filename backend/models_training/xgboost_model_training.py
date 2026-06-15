import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import warnings
import joblib

from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor

from sklearn.model_selection import RandomizedSearchCV
from scipy.stats import randint, uniform

warnings.filterwarnings("ignore")

DATA_PATH = "processed_m5.csv"


# =========================
# LOAD DATA
# =========================
def load_data():
    df = pd.read_csv(DATA_PATH)
    df["date"] = pd.to_datetime(df["date"])
    return df


# =========================
# TIME SPLIT
# =========================
def time_split(df):
    df = df.sort_values("date").reset_index(drop=True)

    split = int(len(df) * 0.8)

    train = df.iloc[:split].copy()
    test = df.iloc[split:].copy()

    return train, test


# =========================
# FEATURE ENGINEERING (FULL)
# =========================
def create_features(df):
    df = df.copy()
    df = df.sort_values(["item_id", "date"]).reset_index(drop=True)

    # -------------------------
    # TIME FEATURES
    # -------------------------
    df["day"] = df["date"].dt.day
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year
    df["weekday"] = df["date"].dt.weekday

    df["is_weekend"] = df["weekday"].isin([5, 6]).astype(int)

    # -------------------------
    # TREND FEATURES
    # -------------------------
    df["timestep"] = np.arange(len(df))
    df["log_trend"] = np.log1p(df["timestep"])

    # -------------------------
    # LAG FEATURES
    # -------------------------
    for lag in [1, 7, 28]:
        df[f"lag_{lag}"] = df.groupby("item_id")["sales"].shift(lag)

    # -------------------------
    # ROLLING FEATURES
    # -------------------------
    for window in [7, 14, 28]:
        df[f"roll_mean_{window}"] = (
            df.groupby("item_id")["sales"]
            .shift(1)
            .rolling(window)
            .mean()
        )

        df[f"roll_std_{window}"] = (
            df.groupby("item_id")["sales"]
            .shift(1)
            .rolling(window)
            .std()
        )

    # -------------------------
    # PRICE FEATURES
    # -------------------------
    if "sell_price" in df.columns:
        df["sell_price"] = df["sell_price"].fillna(df["sell_price"].median())

        df["price_log"] = np.log1p(df["sell_price"])

        df["price_change"] = df.groupby("item_id")["sell_price"].pct_change()

        df["price_vs_mean"] = df["sell_price"] / (
            df.groupby("item_id")["sell_price"].transform("mean")
        )

    # -------------------------
    # TIME INTERACTIONS
    # -------------------------
    df["month_weekday"] = df["month"] * df["weekday"]
    df["price_weekday"] = df["sell_price"] * df["weekday"] if "sell_price" in df.columns else 0

    return df


# =========================
# PREPARE DATA FOR MODEL
# =========================
def prepare_data(train_df, test_df):

    train_df = create_features(train_df)
    test_df = create_features(test_df)

    cat_cols = [
        "item_id",
        "dept_id",
        "cat_id",
        "store_id",
        "state_id",
        "event_name_1",
        "event_type_1",
        "event_name_2",
        "event_type_2"
    ]

    for col in cat_cols:
        if col in train_df.columns:
            train_df[col] = train_df[col].astype("category")
            test_df[col] = test_df[col].astype("category")

    drop_cols = ["date", "sales", "id", "d"]

    X_train = train_df.drop(columns=drop_cols)
    y_train = train_df["sales"]

    X_test = test_df.drop(columns=drop_cols)
    y_test = test_df["sales"]

    # clean NaN from lags/rolling
    X_train = X_train.fillna(0)
    X_test = X_test.fillna(0)

    return X_train, X_test, y_train, y_test


# =========================
# TRAIN MODEL
# =========================
def train_model(X_train, y_train, X_test, y_test):

    # =========================
    # LOG TRANSFORM (CRITICAL)
    # =========================
    y_train_log = np.log1p(y_train)
    y_test_log = np.log1p(y_test)

    # =========================
    # BASE MODEL
    # =========================
    xgb = XGBRegressor(
        objective="reg:squarederror",
        tree_method="hist",
        enable_categorical=True,
        random_state=42
    )

    # =========================
    # HYPERPARAM GRID
    # =========================
    param_dist = {
        "n_estimators": randint(300, 1200),
        "max_depth": randint(3, 10),
        "learning_rate": uniform(0.01, 0.2),
        "subsample": uniform(0.6, 0.4),
        "colsample_bytree": uniform(0.6, 0.4),
        "min_child_weight": randint(1, 10),
        "gamma": uniform(0, 5)
    }

    # =========================
    # RANDOM SEARCH CV
    # =========================
    search = RandomizedSearchCV(
        estimator=xgb,
        param_distributions=param_dist,
        n_iter=25,
        scoring="neg_mean_absolute_error",
        cv=3,
        verbose=1,
        random_state=42,
        n_jobs=-1
    )

    search.fit(X_train, y_train_log)

    best_model = search.best_estimator_

    print("\n===== BEST PARAMS =====")
    print(search.best_params_)

    # =========================
    # PREDICTIONS
    # =========================
    preds_log = best_model.predict(X_test)
    preds = np.expm1(preds_log)   # обратно до sales scale

    # =========================
    # METRICS
    # =========================
    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))

    print("\n===== RESULTS =====")
    print(f"MAE : {mae:.4f}")
    print(f"RMSE: {rmse:.4f}")

    # =========================
    # ACTUAL vs PRED
    # =========================
    plt.figure()
    plt.plot(y_test.values[:200], label="Actual")
    plt.plot(preds[:200], label="Predicted")
    plt.title("Actual vs Predicted (Tuned XGB)")
    plt.legend()
    plt.show()

    # =========================
    # RESIDUALS
    # =========================
    residuals = y_test.values - preds

    plt.figure()
    plt.hist(residuals, bins=50)
    plt.title("Residual Distribution")
    plt.show()

    # =========================
    # FEATURE IMPORTANCE
    # =========================
    from xgboost import plot_importance

    plt.figure(figsize=(10, 6))
    plot_importance(best_model, max_num_features=15)
    plt.title("Feature Importance")
    plt.show()

    # =========================
    # SAVE MODEL
    # =========================
    joblib.dump(best_model, "xgb_model_tuned.pkl")

    return best_model

# =========================
# MAIN
# =========================
if __name__ == "__main__":

    print("Loading data...")
    df = load_data()

    print("Splitting data...")
    train_df, test_df = time_split(df)

    print(f"Train shape: {train_df.shape}")
    print(f"Test shape : {test_df.shape}")

    print("\nBuilding features...")
    X_train, X_test, y_train, y_test = prepare_data(train_df, test_df)

    print("\nTarget statistics (y_test):")
    print(y_test.describe())

    print("\nTraining model...")
    model = train_model(X_train, y_train, X_test, y_test)

    print("\nDone.")