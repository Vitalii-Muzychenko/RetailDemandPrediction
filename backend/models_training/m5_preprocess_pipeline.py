import pandas as pd
import numpy as np
import os

# =========================
# CONFIG
# =========================
DATA_PATH = "./m5_forecasting_accuracy_dataset/"

SALES_FILE = DATA_PATH + "sales_train_evaluation.csv"
CALENDAR_FILE = DATA_PATH + "calendar.csv"
PRICES_FILE = DATA_PATH + "sell_prices.csv"

OUTPUT_DIR = "./processed_chunks/"
os.makedirs(OUTPUT_DIR, exist_ok=True)

LAGS = [1, 7, 14, 28]
ROLLING_WINDOWS = [7, 14, 28]


# =========================
# LOAD GLOBAL DATA (SMALL)
# =========================
def load_static_data():
    calendar = pd.read_csv(CALENDAR_FILE)
    prices = pd.read_csv(PRICES_FILE)

    calendar["date"] = pd.to_datetime(calendar["date"])

    # reduce memory
    prices["sell_price"] = prices["sell_price"].astype(np.float32)

    return calendar, prices


# =========================
# FEATURE ENGINEERING (PER ITEM)
# =========================
def process_item(item_row, calendar, prices):

    item_id = item_row["id"]
    sales = item_row[6:].astype(np.float32).values

    # build time index
    dates = calendar["date"].iloc[:len(sales)].values

    df = pd.DataFrame({
        "date": dates,
        "sales": sales
    })

    df["sales"] = df["sales"].ffill()
    df["sales"] = df["sales"].fillna(df["sales"].mean())

    # log transform (stabilization)
    df["sales"] = np.log1p(df["sales"])

    # =========================
    # CALENDAR FEATURES
    # =========================
    df = df.merge(calendar[[
        "date",
        "wday",
        "month",
        "year",
        "snap_CA",
        "snap_TX",
        "snap_WI"
    ]], on="date", how="left")

    df.fillna(0, inplace=True)

    # =========================
    # PRICE FEATURES (SAFE AGGREGATION)
    # =========================
    item_prices = prices[prices["item_id"] == item_id.split("_")[1]]
    if len(item_prices) > 0:
        avg_price = item_prices["sell_price"].mean()
    else:
        avg_price = 0

    df["sell_price"] = avg_price

    # =========================
    # TIME FEATURES
    # =========================
    df["dayofweek"] = df["date"].dt.dayofweek
    df["month"] = df["date"].dt.month
    df["year"] = df["date"].dt.year

    # =========================
    # LAGS
    # =========================
    for lag in LAGS:
        df[f"lag_{lag}"] = df["sales"].shift(lag)

    # =========================
    # ROLLING FEATURES
    # =========================
    for w in ROLLING_WINDOWS:
        df[f"roll_mean_{w}"] = df["sales"].shift(1).rolling(w).mean()
        df[f"roll_std_{w}"] = df["sales"].shift(1).rolling(w).std()

    # =========================
    # CLEAN (SAFE)
    # =========================
    df.replace([np.inf, -np.inf], np.nan, inplace=True)
    df.fillna(0, inplace=True)

    df["id"] = item_id

    return df


# =========================
# MAIN PIPELINE (STREAMING)
# =========================
def run_pipeline(sample_size=None):

    calendar, prices = load_static_data()
    sales = pd.read_csv(SALES_FILE)

    if sample_size:
        sales = sales.head(sample_size)

    print(f"Processing {len(sales)} items...")

    for idx, row in sales.iterrows():

        df_item = process_item(row, calendar, prices)

        file_path = f"{OUTPUT_DIR}{row['id']}.parquet"
        df_item.to_parquet(file_path, index=False)

        if idx % 100 == 0:
            print(f"Processed {idx} items...")


# =========================
# EXECUTION
# =========================
if __name__ == "__main__":
    run_pipeline(sample_size=None)