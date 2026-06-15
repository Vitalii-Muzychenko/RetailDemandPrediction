"""
Pydantic schemas shared across all routers.

Importing `from ..schemas import X` (from within app/routers/*) or
`from .schemas import X` (from within app/main.py) pulls from this
package's namespace, so every model referenced by routers/* must be
defined (or re-exported) here.
"""
from typing import Optional, Literal
from pydantic import BaseModel


# ── Data Management (/api/data) ──────────────────────────────────────────

class DataRow(BaseModel):
    id: str = ""
    date: str          # ISO format: YYYY-MM-DD
    product: str
    category: str
    sales: float
    price: float


class DataUploadResponse(BaseModel):
    inserted: int
    rows: list[DataRow]


# ── Forecasting (/api/forecast) ──────────────────────────────────────────

class ForecastRequest(BaseModel):
    product: str
    category: str
    period: str = "Тиждень"     # "День" | "Тиждень" | "Місяць"
    steps: int = 7
    show_arima: bool = False


class ForecastPoint(BaseModel):
    date: str
    actual: Optional[float] = None
    xgboost: Optional[float] = None
    lgbm: Optional[float] = None
    arima: Optional[float] = None


class ModelMetrics(BaseModel):
    mae: float
    rmse: float
    mape: float


class ForecastResponse(BaseModel):
    product: str
    category: str
    period: str
    series: list[ForecastPoint]
    xgb_metrics: ModelMetrics
    lgbm_metrics: ModelMetrics
    arima_metrics: Optional[ModelMetrics] = None


# ── Analytics (/api/analytics) ───────────────────────────────────────────

class KeyInsights(BaseModel):
    peak_month: str
    peak_month_pct: float
    best_weekday: str
    best_weekday_pct: float
    optimal_price: float
    optimal_discount_pct: int
    discount_sales_lift_pct: float


class SeasonalityPoint(BaseModel):
    month: str
    sales: float


class WeekdayPoint(BaseModel):
    day: str
    sales: float


class PriceImpactPoint(BaseModel):
    price: float
    demand: float


class DiscountPoint(BaseModel):
    discount: int
    sales: float


class HeatmapRow(BaseModel):
    hour: str
    Mon: float
    Tue: float
    Wed: float
    Thu: float
    Fri: float
    Sat: float
    Sun: float


class AnalyticsResponse(BaseModel):
    insights: KeyInsights
    seasonality: list[SeasonalityPoint]
    weekday: list[WeekdayPoint]
    price_impact: list[PriceImpactPoint]
    discount_effect: list[DiscountPoint]
    heatmap: list[HeatmapRow]


# ── Dashboard (/api/dashboard) ──────────────────────────────────────────

class KpiCard(BaseModel):
    title: str
    value: str
    change: str
    isPositive: bool
    icon: str

class SalesSummaryPoint(BaseModel):
    month: str
    fact: float
    forecast: float

class TopProduct(BaseModel):
    name: str
    sales: float
    growth: int


# ── Decision Support (/api/decisions) ────────────────────────────────────

class Recommendation(BaseModel):
    id: str
    type: Literal["increase", "warning", "opportunity"]
    category: str
    title: str
    description: str
    impact: Literal["high", "medium", "low"]
    metric: str


class DecisionSummary(BaseModel):
    high: int
    medium: int
    low: int
    expected_sales_growth_pct: float
    potential_revenue: float
    products_to_optimize: int


class DecisionResponse(BaseModel):
    recommendations: list[Recommendation]
    summary: DecisionSummary
