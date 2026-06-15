import pandas as pd
import numpy as np
import glob
import os
import joblib
import matplotlib.pyplot as plt
import warnings

from sklearn.metrics import mean_absolute_error, mean_squared_error
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

warnings.filterwarnings("ignore")

# =========================
# CONFIG
# =========================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROCESSED_CHUNKS_DIR = os.path.normpath(
    os.path.join(BASE_DIR, "..", "..", "processed_chunks")
)
PARQUET_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "processed_chunks",
    "*.parquet"
)
TARGET = "sales"

DROP_COLS = ["date", "id", TARGET]

# =========================
# LOAD DATA
# =========================
print("Loading parquet files...")
print(f"Resolved parquet path: {PARQUET_PATH}")

files = glob.glob(PARQUET_PATH)
dfs = []

if len(files) == 0:
    print(f"No parquet files found for pattern: {PARQUET_PATH}")
    print(f"Current working directory: {os.getcwd()}")
    raise FileNotFoundError(f"No parquet files found for pattern: {PARQUET_PATH}")

for i, file in enumerate(files):
    df = pd.read_parquet(file)
    dfs.append(df)

    if i % 100 == 0:
        print(f"Loaded {i} files")

data = pd.concat(dfs, ignore_index=True)

print("\nDataset shape:", data.shape)

# =========================
# CLEAN + SORT (CRITICAL FIX)
# =========================
data["date"] = pd.to_datetime(data["date"])
data = data.sort_values("date").reset_index(drop=True)
data = data.sort_values(["item_id", "date"]).reset_index(drop=True)

# =========================
# MEMORY OPTIMIZATION
# =========================
for col in data.select_dtypes(include=["float64"]).columns:
    data[col] = data[col].astype(np.float32)

for col in data.select_dtypes(include=["int64"]).columns:
    data[col] = data[col].astype(np.int32)

# =========================
# ENCODE CATEGORICALS
# =========================
string_cols = data.select_dtypes(include=["object"]).columns

if len(string_cols) > 0:
    print("\nEncoding categorical columns...")

    for col in string_cols:
        data[col] = data[col].astype("category").cat.codes

# =========================
# FEATURES / TARGET
# =========================
X = data.drop(columns=[c for c in DROP_COLS if c in data.columns])
y = data[TARGET]

# =========================
# TIME-AWARE SPLIT (FIXED)
# =========================
split_date = data["date"].quantile(0.8)

train_data = data[data["date"] <= split_date]
test_data = data[data["date"] > split_date]

X_train = train_data.drop(columns=[c for c in DROP_COLS if c in train_data.columns])
X_test = test_data.drop(columns=[c for c in DROP_COLS if c in test_data.columns])

y_train = train_data[TARGET]
y_test = test_data[TARGET]

print("\nTrain shape:", X_train.shape)
print("Test shape :", X_test.shape)

# =========================
# EVALUATION
# =========================
def evaluate_model(name, y_true, preds):

    preds = np.expm1(preds)
    y_true = np.expm1(y_true)

    preds = np.clip(preds, 0, None)

    mae = mean_absolute_error(y_true, preds)
    rmse = np.sqrt(mean_squared_error(y_true, preds))

    denominator = np.mean(np.diff(y_true) ** 2 + 1e-8)
    rmsse = np.sqrt(np.mean((y_true - preds) ** 2) / denominator)

    wape = (np.sum(np.abs(y_true - preds)) / np.sum(y_true)) * 100

    print(f"\n===== {name} RESULTS =====")
    print(f"MAE : {mae:.4f}")
    print(f"RMSE: {rmse:.4f}")
    print(f"RMSSE: {rmsse:.4f}")
    print(f"WAPE : {wape:.2f}%")

    return preds

# =========================
# XGBOOST MODEL
# =========================
print("\nTraining XGBoost...")

xgb_model = XGBRegressor(
    n_estimators=400,
    learning_rate=0.05,
    max_depth=8,
    subsample=0.8,
    colsample_bytree=0.8,
    tree_method="hist",
    random_state=42
)

xgb_model.fit(X_train, y_train)

xgb_preds_raw = xgb_model.predict(X_test)
xgb_preds = evaluate_model("XGBOOST", y_test, xgb_preds_raw)

joblib.dump(xgb_model, "global_xgb_model.pkl")

print("Saved: global_xgb_model.pkl")

# =========================
# LIGHTGBM MODEL
# =========================
print("\nTraining LightGBM...")

lgbm_model = LGBMRegressor(
    n_estimators=400,
    learning_rate=0.05,
    max_depth=8,
    subsample=0.8,
    colsample_bytree=0.8,
    random_state=42
)

lgbm_model.fit(X_train, y_train)

lgbm_preds_raw = lgbm_model.predict(X_test)
lgbm_preds = evaluate_model("LIGHTGBM", y_test, lgbm_preds_raw)

joblib.dump(lgbm_model, "global_lgbm_model.pkl")

print("Saved: global_lgbm_model.pkl")

# =========================
# FORECAST PLOT (FIXED)
# =========================
y_real = np.expm1(y_test.values)

plt.figure(figsize=(14, 6))

plt.plot(y_real[:200], label="Actual", linewidth=2)
plt.plot(xgb_preds[:200], label="XGBoost", linewidth=2)
plt.plot(lgbm_preds[:200], label="LightGBM", linewidth=2)

plt.title("Time-aware Forecast Comparison (FIXED)")
plt.xlabel("Time")
plt.ylabel("Sales")

plt.legend()
plt.grid(True)

plt.show()

# =========================
# FEATURE IMPORTANCE
# =========================
importance = pd.DataFrame({
    "feature": X_train.columns,
    "importance": xgb_model.feature_importances_
})

importance = importance.sort_values("importance", ascending=False)

print("\nTop Features:")
print(importance.head(15))

plt.figure(figsize=(10, 6))

plt.barh(
    importance["feature"][:15],
    importance["importance"][:15]
)

plt.title("Top 15 Feature Importances (XGBoost)")
plt.gca().invert_yaxis()

plt.show()