import pandas as pd
import numpy as np

# =========================
# LOAD DATA
# =========================

def load_data(path="processed_m5.csv"):
    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    return df


def time_split(df, split_date="2016-01-01"):
    train = df[df["date"] < split_date]
    test = df[df["date"] >= split_date]
    return train, test
    
print(train_df.shape)
print(test_df.shape)
print(df["date"].min(), df["date"].max())