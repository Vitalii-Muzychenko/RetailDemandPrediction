import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import joblib
import json

from statsmodels.tsa.statespace.sarimax import SARIMAX
from sklearn.metrics import mean_absolute_error, mean_squared_error
from pathlib import Path

# =========================
# LOAD DATA
# =========================
BASE_DIR = Path(__file__).resolve().parent
DATA_FOLDER = BASE_DIR / "m5_forecasting_accuracy_dataset"

sales = pd.read_csv(DATA_FOLDER / "sales_train_validation.csv")
calendar = pd.read_csv(DATA_FOLDER / "calendar.csv")

calendar["date"] = pd.to_datetime(calendar["date"])

# =========================
# BUILD TIME SERIES
# =========================
series = sales.iloc[:, 6:].mean(axis=0).values.astype(float)

dates = calendar["date"].iloc[:len(series)].values

df = pd.DataFrame({
    "date": dates,
    "sales": series
})

df = df.sort_values("date").reset_index(drop=True)

# =========================
# CLEANING
# =========================
df["sales"] = df["sales"].ffill()
df["sales"] = df["sales"].fillna(df["sales"].mean())

# log transform
df["sales"] = np.log1p(df["sales"])

# =========================
# CALENDAR FEATURES
# =========================
df = df.merge(
    calendar[[
        "date",
        "wday",
        "month",
        "year",
        "snap_CA",
        "snap_TX",
        "snap_WI"
    ]],
    on="date",
    how="left"
)

df[["snap_CA", "snap_TX", "snap_WI"]] = df[["snap_CA", "snap_TX", "snap_WI"]].fillna(0)

df["wday"] = df["wday"].fillna(df["wday"].mode()[0])
df["month"] = df["month"].ffill()
df["year"] = df["year"].ffill()

# =========================
# FEATURES
# =========================
features = ["wday", "month", "year", "snap_CA", "snap_TX", "snap_WI"]

X = df[features]
y = df["sales"]

# =========================
# TRAIN / TEST SPLIT
# =========================
train_size = len(df) - 28

X_train = X.iloc[:train_size]
X_test = X.iloc[train_size:]

y_train = y.iloc[:train_size]
y_test = y.iloc[train_size:]

# =========================
# MODEL CONFIG
# =========================
config = {
    "order": (1, 1, 1),
    "seasonal_order": (1, 1, 1, 7),
    "features": features
}

# =========================
# SARIMAX MODEL
# =========================
model = SARIMAX(
    y_train,
    exog=X_train,
    order=config["order"],
    seasonal_order=config["seasonal_order"],
    enforce_stationarity=False,
    enforce_invertibility=False
)

results = model.fit(disp=False)

# =========================
# FORECAST
# =========================
forecast = results.predict(
    start=len(y_train),
    end=len(y_train) + len(y_test) - 1,
    exog=X_test
)

# =========================
# INVERSE TRANSFORM
# =========================
forecast = np.expm1(forecast)
y_test_real = np.expm1(y_test)

forecast = np.clip(forecast, 0, None)

# =========================
# METRICS
# =========================
mae = mean_absolute_error(y_test_real, forecast)
rmse = np.sqrt(mean_squared_error(y_test_real, forecast))
mape = np.mean(np.abs((y_test_real - forecast) / (y_test_real + 1e-9))) * 100

print("\n===== SARIMAX METRICS =====")
print(f"MAE : {mae:.4f}")
print(f"RMSE: {rmse:.4f}")
print(f"MAPE: {mape:.2f}%")

# =========================
# RESULTS DF
# =========================
result_df = pd.DataFrame({
    "date": df["date"].iloc[train_size:].values,
    "actual": y_test_real.values,
    "predicted": forecast.values
})

result_df.to_csv("sarimax_predictions.csv", index=False)
print(result_df.head(5))

# =========================
# PLOT
# =========================
plt.figure(figsize=(12, 5))
plt.plot(df["date"].iloc[-28:], result_df["actual"], label="Actual Sales")
plt.plot(df["date"].iloc[-28:], result_df["predicted"], label="Predicted Sales")
plt.title("SARIMAX Forecast vs Actual")
plt.xlabel("Time (last 28 days)")
plt.ylabel("Sales")
plt.legend()
plt.grid()
plt.show()

# =========================
# SAVE MODEL + CONFIG
# =========================
import os
os.makedirs("models", exist_ok=True)

# model
joblib.dump(results, "models/sarimax_model.pkl")

# config
with open("models/sarimax_config.json", "w") as f:
    json.dump(config, f)

# features
joblib.dump(features, "models/sarimax_features.pkl")

print("\nModel, config and features saved successfully!")