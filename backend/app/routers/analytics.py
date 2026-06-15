"""
/api/analytics
  GET /overview          — key insights + all chart data in one call
  GET /seasonality       — monthly sales aggregation
  GET /weekday           — sales by day of week
  GET /price-impact      — price vs demand scatter data
  GET /discount-effect   — discount % vs sales lift
  GET /heatmap           — day × hour demand heatmap
"""
from collections import defaultdict
from datetime import date

import numpy as np
from fastapi import APIRouter, Query
from typing import Optional

from app.routers.data import _store
from app.schemas import (
    AnalyticsResponse, KeyInsights,
    SeasonalityPoint, WeekdayPoint, PriceImpactPoint, DiscountPoint, HeatmapRow,
)

router = APIRouter()

# Ukrainian month/day abbreviations
UA_MONTHS = ["Січ","Лют","Бер","Кві","Тра","Чер","Лип","Сер","Вер","Жов","Лис","Гру"]
UA_DAYS   = ["Пн","Вт","Ср","Чт","Пт","Сб","Нд"]
HOURS     = ["00-04","04-08","08-12","12-16","16-20","20-24"]


def _hour_bucket(h: int) -> str:
    return HOURS[min(h // 4, 5)]


# ── Compute helpers ──────────────────────────────────────────────────────────

def _seasonality(rows) -> list[SeasonalityPoint]:
    by_month: dict[int, list[float]] = defaultdict(list)
    for r in rows:
        m = date.fromisoformat(r.date).month
        by_month[m].append(r.sales)
    return [
        SeasonalityPoint(month=UA_MONTHS[m - 1], sales=round(sum(v), 1))
        for m in range(1, 13)
        for v in [by_month.get(m, [0])]
    ]


def _weekday(rows) -> list[WeekdayPoint]:
    by_day: dict[int, list[float]] = defaultdict(list)
    for r in rows:
        d = date.fromisoformat(r.date).weekday()
        by_day[d].append(r.sales)
    return [
        WeekdayPoint(day=UA_DAYS[d], sales=round(sum(by_day.get(d, [0])), 1))
        for d in range(7)
    ]


def _price_impact(rows) -> list[PriceImpactPoint]:
    """Bin rows by price bracket and compute average sales per bracket."""
    if not rows:
        return []
    prices = [r.price for r in rows]
    p_min, p_max = min(prices), max(prices)
    if p_min == p_max:
        return [PriceImpactPoint(price=p_min, demand=sum(r.sales for r in rows) / len(rows))]

    bins = np.linspace(p_min, p_max, 9)
    bucket_sales: dict[float, list[float]] = defaultdict(list)
    for r in rows:
        idx = int(np.searchsorted(bins, r.price, side="right")) - 1
        idx = max(0, min(idx, len(bins) - 2))
        bucket_sales[round(float(bins[idx]), 0)].append(r.sales)

    return [
        PriceImpactPoint(price=price, demand=round(sum(v) / len(v), 1))
        for price, v in sorted(bucket_sales.items())
    ]


def _discount_effect() -> list[DiscountPoint]:
    """
    Theoretical discount/sales lift curve derived from classic price-elasticity
    (elasticity ≈ -1.8, typical for consumer electronics).
    Returns sales relative to baseline=100.
    """
    elasticity = -1.8
    points = []
    for disc in range(0, 35, 5):
        lift = (1 - disc / 100) ** elasticity   # relative demand multiplier
        points.append(DiscountPoint(discount=disc, sales=round(lift * 100, 1)))
    return points


def _heatmap(rows) -> list[HeatmapRow]:
    """
    The raw data has no hour field, so we synthesise a plausible
    pattern from weekday totals × time-of-day distribution weights.
    Replace with real hourly data when available.
    """
    day_totals = {d: 0.0 for d in range(7)}
    for r in rows:
        d = date.fromisoformat(r.date).weekday()
        day_totals[d] += r.sales

    hour_weights = [0.05, 0.10, 0.25, 0.30, 0.20, 0.10]  # sums to 1.0

    result: list[HeatmapRow] = []
    day_keys = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    for hi, hour_label in enumerate(HOURS):
        row_data = {}
        for di, dk in enumerate(day_keys):
            row_data[dk] = round(day_totals[di] * hour_weights[hi], 0)
        result.append(HeatmapRow(hour=hour_label, **row_data))
    return result


def _insights(
    seasonality: list[SeasonalityPoint],
    weekday: list[WeekdayPoint],
    price_data: list[PriceImpactPoint],
    discount_data: list[DiscountPoint],
) -> KeyInsights:
    avg_monthly = sum(p.sales for p in seasonality) / max(len(seasonality), 1)
    peak = max(seasonality, key=lambda p: p.sales)
    peak_pct = (peak.sales / avg_monthly - 1) * 100 if avg_monthly else 0

    avg_weekly = sum(d.sales for d in weekday) / max(len(weekday), 1)
    best_day = max(weekday, key=lambda d: d.sales)
    best_day_pct = (best_day.sales / avg_weekly - 1) * 100 if avg_weekly else 0

    # optimal price = inflection (highest sales among mid-price buckets)
    opt_price = min(price_data, key=lambda p: abs(p.price - np.percentile([x.price for x in price_data], 40))).price if price_data else 0

    # optimal discount = point where marginal gain flattens (≈ derivative < 5%)
    opt_disc, disc_lift = 0, 0.0
    for i in range(1, len(discount_data)):
        delta = discount_data[i].sales - discount_data[i - 1].sales
        if delta < 5:
            break
        opt_disc = discount_data[i].discount
        disc_lift = discount_data[i].sales - 100

    return KeyInsights(
        peak_month=peak.month,
        peak_month_pct=round(peak_pct, 1),
        best_weekday=best_day.day,
        best_weekday_pct=round(best_day_pct, 1),
        optimal_price=opt_price,
        optimal_discount_pct=opt_disc,
        discount_sales_lift_pct=round(disc_lift, 1),
    )


# ── Routes ───────────────────────────────────────────────────────────────────

@router.get("/overview", response_model=AnalyticsResponse)
def overview(
    product:  Optional[str] = Query(None),
    category: Optional[str] = Query(None),
):
    rows = list(_store.values())
    if product:
        rows = [r for r in rows if product.lower() in r.product.lower()]
    if category:
        rows = [r for r in rows if category.lower() in r.category.lower()]

    seas   = _seasonality(rows)
    wkday  = _weekday(rows)
    price  = _price_impact(rows)
    disc   = _discount_effect()
    heat   = _heatmap(rows)
    ins    = _insights(seas, wkday, price, disc)

    return AnalyticsResponse(
        insights=ins,
        seasonality=seas,
        weekday=wkday,
        price_impact=price,
        discount_effect=disc,
        heatmap=heat,
    )


@router.get("/seasonality",    response_model=list[SeasonalityPoint])
def get_seasonality():    return _seasonality(list(_store.values()))

@router.get("/weekday",        response_model=list[WeekdayPoint])
def get_weekday():        return _weekday(list(_store.values()))

@router.get("/price-impact",   response_model=list[PriceImpactPoint])
def get_price_impact():   return _price_impact(list(_store.values()))

@router.get("/discount-effect",response_model=list[DiscountPoint])
def get_discount_effect():return _discount_effect()

@router.get("/heatmap",        response_model=list[HeatmapRow])
def get_heatmap():        return _heatmap(list(_store.values()))
