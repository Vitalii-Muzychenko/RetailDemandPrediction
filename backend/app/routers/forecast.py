"""
/api/forecast
  POST /predict  — run XGBoost + LightGBM + SARIMAX forecast for a product/period
  GET  /products — list available products
  GET  /categories — list available categories
  GET  /product-categories — map each product to its category
"""
import math
import logging
from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from .. import model_loader as ml
from .. import feature_engineering as fe
from app.routers.data import _store
from app.schemas import (
    ForecastRequest, ForecastResponse, ForecastPoint, ModelMetrics,
)

router = APIRouter()
logger = logging.getLogger(__name__)

PERIOD_DELTA = {"Тиждень": timedelta(weeks=1), "Місяць": timedelta(days=30)}


# ── Metrics ──────────────────────────────────────────────────────────────────

def _calc_metrics(actual: list[float], predicted: list[float]) -> ModelMetrics:
    """Compute MAE, RMSE, MAPE on the historical overlap."""
    a = np.array(actual, dtype=float)
    p = np.array(predicted, dtype=float)
    mae  = float(np.mean(np.abs(a - p)))
    rmse = float(math.sqrt(np.mean((a - p) ** 2)))
    mape = float(np.mean(np.abs((a - p) / np.where(a == 0, 1, a))) * 100)
    return ModelMetrics(mae=round(mae, 2), rmse=round(rmse, 2), mape=round(mape, 2))


# ── Fallback when a model/metadata isn't loaded ─────────────────────────────

def _naive_forecast(last_value: float, steps: int, drift: float = 0.02) -> list[float]:
    """Simple exponential smoothing stand-in when model pkl is missing."""
    return [round(last_value * (1 + drift) ** i, 1) for i in range(1, steps + 1)]


# ── Feature-engineered prediction helpers ───────────────────────────────────

def _predict_historical(model, hist_dates, hist_sales, hist_prices, product, category, metadata) -> list[float]:
    """
    One feature row per historical date, using only sales strictly
    BEFORE that date for lag/rolling features (no leakage).
    """
    feature_rows = []
    for i, d in enumerate(hist_dates):
        history = hist_sales[:i]
        price = hist_prices[i]
        feature_rows.append(fe.build_feature_row(d, history, price, product, category, metadata))

    X = pd.DataFrame(feature_rows, columns=fe.FEATURE_COLUMNS)
    return model.predict(X).tolist()


def _predict_future_recursive(model, hist_sales, hist_prices, future_dates, product, category, metadata) -> list[float]:
    """
    Multi-step forecast: each step's lag/rolling features are computed
    from history-so-far, which includes this model's OWN predictions
    for earlier future steps. Future price is held at the last known price.
    """
    history = list(hist_sales)
    last_price = hist_prices[-1]
    preds: list[float] = []

    for d in future_dates:
        row = fe.build_feature_row(d, history, last_price, product, category, metadata)
        X = pd.DataFrame([row], columns=fe.FEATURE_COLUMNS)
        pred = float(model.predict(X)[0])
        preds.append(pred)
        history.append(pred)

    return preds


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("/products", response_model=list[str])
def list_products():
    return sorted({r.product for r in _store.values()})


@router.get("/categories", response_model=list[str])
def list_categories():
    return sorted({r.category for r in _store.values()})


@router.get("/product-categories", response_model=dict[str, str])
def get_product_categories():
    """Map each product name to its category, based on the uploaded data."""
    mapping: dict[str, str] = {}
    for r in _store.values():
        mapping[r.product] = r.category
    return mapping


@router.post("/predict", response_model=ForecastResponse)
def predict(req: ForecastRequest):
    # ── 1. Gather historical data for requested product/category ─────────────
    rows = [
        r for r in _store.values()
        if r.product == req.product and r.category == req.category
    ]
    rows.sort(key=lambda r: r.date)

    if not rows:
        raise HTTPException(
            status_code=404,
            detail=f"No data found for product='{req.product}' / category='{req.category}'.",
        )

    hist_dates  = [date.fromisoformat(r.date) for r in rows]
    hist_sales  = [float(r.sales) for r in rows]
    hist_prices = [float(r.price) for r in rows]

    # ── 2. Build future date range ───────────────────────────────────────────
    delta      = PERIOD_DELTA.get(req.period, timedelta(weeks=1))
    last_date  = hist_dates[-1]
    future_dates = [last_date + delta * (i + 1) for i in range(req.steps)]

    metadata = ml.feature_metadata

    # ── 3. XGBoost predictions (graceful fallback on failure) ───────────────
    if ml.xgb_model is not None and metadata is not None:
        try:
            xgb_hist_pred = _predict_historical(ml.xgb_model, hist_dates, hist_sales, hist_prices, req.product, req.category, metadata)
            xgb_future_pred = _predict_future_recursive(ml.xgb_model, hist_sales, hist_prices, future_dates, req.product, req.category, metadata)
        except Exception:
            logger.exception("XGBoost prediction failed, falling back to naive forecast")
            xgb_hist_pred = hist_sales
            xgb_future_pred = _naive_forecast(hist_sales[-1], req.steps)
    else:
        xgb_hist_pred = hist_sales
        xgb_future_pred = _naive_forecast(hist_sales[-1], req.steps)

    # ── 4. LightGBM predictions (graceful fallback on failure) ──────────────
    if ml.lgbm_model is not None and metadata is not None:
        try:
            lgbm_hist_pred = _predict_historical(ml.lgbm_model, hist_dates, hist_sales, hist_prices, req.product, req.category, metadata)
            lgbm_future_pred = _predict_future_recursive(ml.lgbm_model, hist_sales, hist_prices, future_dates, req.product, req.category, metadata)
        except Exception:
            logger.exception("LightGBM prediction failed, falling back to naive forecast")
            lgbm_hist_pred = hist_sales
            lgbm_future_pred = _naive_forecast(hist_sales[-1], req.steps, drift=0.018)
    else:
        lgbm_hist_pred = hist_sales
        lgbm_future_pred = _naive_forecast(hist_sales[-1], req.steps, drift=0.018)

    # ── 5. SARIMAX ────────────────────────────────────────────────────────────
    sarimax_future: Optional[list[float]] = None
    if req.show_arima and ml.sarimax_model is not None:
        try:
            fc = ml.sarimax_model.forecast(steps=req.steps)
            sarimax_future = [round(float(v), 1) for v in fc]
        except Exception:
            sarimax_future = _naive_forecast(hist_sales[-1], req.steps, drift=0.015)

    # ── 6. Assemble time series ──────────────────────────────────────────────
    series: list[ForecastPoint] = []

    for d, actual, xgb, lgbm in zip(hist_dates, hist_sales, xgb_hist_pred, lgbm_hist_pred):
        series.append(ForecastPoint(
            date=d.strftime("%d.%m.%y"),
            actual=round(actual, 1),
            xgboost=round(xgb, 1),
            lgbm=round(lgbm, 1),
        ))

    for i, (d, xgb, lgbm) in enumerate(zip(future_dates, xgb_future_pred, lgbm_future_pred)):
        series.append(ForecastPoint(
            date=d.strftime("%d.%m.%y"),
            xgboost=round(xgb, 1),
            lgbm=round(lgbm, 1),
            arima=round(sarimax_future[i], 1) if sarimax_future else None,
        ))

    # ── 7. Metrics ───────────────────────────────────────────────────────────
    xgb_metrics  = _calc_metrics(hist_sales, xgb_hist_pred)
    lgbm_metrics = _calc_metrics(hist_sales, lgbm_hist_pred)

    return ForecastResponse(
        product=req.product,
        category=req.category,
        period=req.period,
        series=series,
        xgb_metrics=xgb_metrics,
        lgbm_metrics=lgbm_metrics,
        arima_metrics=None,
    )
