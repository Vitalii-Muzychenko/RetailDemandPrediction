"""
Shared feature engineering for the demand-forecasting models.

This module is the single source of truth for how raw
(date, sales-history, price, product, category) data is turned into the
feature vector the LightGBM / XGBoost models expect. It is used by:

  - train_models.py        (offline training script)
  - app/routers/forecast.py (FastAPI inference)

Keeping the logic here guarantees training and inference can never
silently drift apart.
"""
from __future__ import annotations

import math
from datetime import date
from typing import Sequence

import numpy as np

# ── Config ────────────────────────────────────────────────────────────────

LAG_PERIODS = [1, 7, 28]
ROLLING_WINDOWS = [7, 14, 28]

# Final feature column order — MUST match training exactly.
FEATURE_COLUMNS: list[str] = (
    ["day_of_week", "day_of_month", "month", "year", "quarter", "is_weekend", "week_of_year"]
    + ["timestep", "log_trend"]
    + [f"lag_{p}" for p in LAG_PERIODS]
    + [f"roll_mean_{w}" for w in ROLLING_WINDOWS]
    + [f"roll_std_{w}" for w in ROLLING_WINDOWS]
    + ["price", "price_log", "price_vs_mean"]
    + ["product_code", "category_code"]
)


# ── Feature blocks ────────────────────────────────────────────────────────

def calendar_features(d: date) -> dict:
    return {
        "day_of_week":  d.weekday(),
        "day_of_month": d.day,
        "month":        d.month,
        "year":         d.year,
        "quarter":      (d.month - 1) // 3 + 1,
        "is_weekend":   int(d.weekday() >= 5),
        "week_of_year": d.isocalendar().week,
    }


def trend_features(d: date, min_date: date) -> dict:
    timestep = (d - min_date).days
    return {
        "timestep": timestep,
        "log_trend": math.log1p(max(timestep, 0)),
    }


def lag_rolling_features(history_sales: Sequence[float]) -> dict:
    """
    `history_sales` must contain only sales values STRICTLY BEFORE the
    point being featured (history_sales[-1] = previous period's value).

    Mirrors the training script's `.shift(1).rolling(w)` + `fillna(0)`:
    if there isn't enough history for a lag/window, the feature is 0.0.
    """
    feats: dict = {}
    n = len(history_sales)

    for p in LAG_PERIODS:
        feats[f"lag_{p}"] = float(history_sales[-p]) if n >= p else 0.0

    for w in ROLLING_WINDOWS:
        if n >= w:
            window = history_sales[-w:]
            feats[f"roll_mean_{w}"] = float(np.mean(window))
            feats[f"roll_std_{w}"] = float(np.std(window, ddof=1))
        else:
            feats[f"roll_mean_{w}"] = 0.0
            feats[f"roll_std_{w}"] = 0.0

    return feats


def price_features(price: float, product_price_mean: float) -> dict:
    return {
        "price": float(price),
        "price_log": math.log1p(max(price, 0.0)),
        "price_vs_mean": float(price / product_price_mean) if product_price_mean else 1.0,
    }


def category_codes(product: str, category: str, products: list[str], categories: list[str]) -> dict:
    """
    Encode product/category as the integer index into the saved vocab
    from training. Unknown values (e.g. a brand-new product uploaded
    after training) map to code 0 rather than raising.
    """
    try:
        product_code = products.index(product)
    except ValueError:
        product_code = 0
    try:
        category_code = categories.index(category)
    except ValueError:
        category_code = 0
    return {"product_code": product_code, "category_code": category_code}


def build_feature_row(
    d: date,
    history_sales: Sequence[float],
    price: float,
    product: str,
    category: str,
    metadata: dict,
) -> dict:
    """
    Build one full feature row (a dict keyed by every name in
    FEATURE_COLUMNS) for date `d`, given the sales history strictly
    before `d`.
    """
    row: dict = {}
    row.update(calendar_features(d))
    row.update(trend_features(d, metadata["min_date"]))
    row.update(lag_rolling_features(history_sales))
    product_price_mean = metadata["product_price_mean"].get(product, price)
    row.update(price_features(price, product_price_mean))
    row.update(category_codes(product, category, metadata["products"], metadata["categories"]))
    return row
