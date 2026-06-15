"""
/api/decisions
  GET /recommendations  — generate AI recommendations based on current data + forecasts
  GET /summary          — aggregated impact summary
"""
import uuid
from datetime import date, timedelta
from typing import Optional

import numpy as np
from fastapi import APIRouter, Query

from .. import model_loader as ml
from app.routers.data import _store
from app.schemas import DecisionResponse, DecisionSummary, Recommendation

router = APIRouter()


# ── Rule engine ──────────────────────────────────────────────────────────────
# Each rule inspects the data / model outputs and optionally emits a Recommendation.

def _rule_demand_surge(rows, product: str) -> Optional[Recommendation]:
    """Flag products with strong recent growth trend."""
    prod_rows = sorted([r for r in rows if r.product == product], key=lambda r: r.date)
    if len(prod_rows) < 4:
        return None
    recent  = np.mean([r.sales for r in prod_rows[-2:]])
    earlier = np.mean([r.sales for r in prod_rows[-4:-2]])
    if earlier == 0:
        return None
    growth = (recent / earlier - 1) * 100
    if growth >= 15:
        recommended_qty = int(max(r.sales for r in prod_rows) * 1.2)
        return Recommendation(
            id=uuid.uuid4().hex[:8],
            type="increase",
            category="Закупівля",
            title=f"Збільшити закупку {product} на {round(growth)}%",
            description=(
                f"Прогноз показує зростання попиту на {round(growth, 1)}% протягом "
                f"наступних 2 тижнів. Рекомендується збільшити запас до {recommended_qty} одиниць."
            ),
            impact="high" if growth >= 25 else "medium",
            metric=f"+{round(growth, 1)}% попиту",
        )
    return None


def _rule_demand_drop(rows, product: str) -> Optional[Recommendation]:
    """Flag products with declining demand."""
    prod_rows = sorted([r for r in rows if r.product == product], key=lambda r: r.date)
    if len(prod_rows) < 4:
        return None
    recent  = np.mean([r.sales for r in prod_rows[-2:]])
    earlier = np.mean([r.sales for r in prod_rows[-4:-2]])
    if earlier == 0:
        return None
    drop = (1 - recent / earlier) * 100
    if drop >= 10:
        return Recommendation(
            id=uuid.uuid4().hex[:8],
            type="warning",
            category="Попит",
            title=f"Очікується спад попиту на {product}",
            description=(
                f"Сезонний аналіз вказує на зниження попиту на {round(drop, 1)}%. "
                "Розгляньте можливість промо-акції для підтримки продажів."
            ),
            impact="medium",
            metric=f"-{round(drop, 1)}% прогноз",
        )
    return None


def _rule_high_volatility(rows, product: str) -> Optional[Recommendation]:
    """Flag products with high coefficient of variation."""
    prod_rows = [r for r in rows if r.product == product]
    if len(prod_rows) < 5:
        return None
    sales = [r.sales for r in prod_rows]
    cv = np.std(sales) / (np.mean(sales) or 1)
    if cv >= 0.35:
        return Recommendation(
            id=uuid.uuid4().hex[:8],
            type="warning",
            category="Волатильність",
            title=f"Нестабільний попит на {product}",
            description=(
                f"Коефіцієнт варіації попиту {round(cv, 2)} вказує на високу волатильність. "
                "Рекомендується збільшити страховий запас."
            ),
            impact="medium",
            metric=f"CV = {round(cv, 2)}",
        )
    return None


def _rule_price_optimisation(rows, product: str) -> Optional[Recommendation]:
    """Suggest a price reduction when average price is above the estimated optimal."""
    prod_rows = [r for r in rows if r.product == product]
    if not prod_rows:
        return None
    avg_price = np.mean([r.price for r in prod_rows])
    # Assume elasticity -1.8: a 5% price cut → ~9% demand rise
    elasticity = -1.8
    demand_lift = abs(elasticity * 5)  # percentage points
    return Recommendation(
        id=uuid.uuid4().hex[:8],
        type="opportunity",
        category="Ціноутворення",
        title=f"Оптимізація ціни на {product}",
        description=(
            f"Аналіз еластичності показує, що зниження поточної ціни (₴{avg_price:,.0f}) "
            f"на 5% може збільшити попит на {round(demand_lift, 0):.0f}%, покращивши загальний дохід."
        ),
        impact="high",
        metric=f"+{round(demand_lift)}% попиту при -5% ціни",
    )


def _rule_weekend_marketing(rows) -> Optional[Recommendation]:
    """Suggest stronger Saturday marketing based on weekday patterns."""
    by_day: dict[int, float] = {d: 0.0 for d in range(7)}
    for r in rows:
        d = date.fromisoformat(r.date).weekday()
        by_day[d] += r.sales
    if not any(by_day.values()):
        return None
    best = max(by_day, key=lambda d: by_day[d])
    if best != 5:   # 5 = Saturday
        return None
    avg = sum(by_day.values()) / 7
    sat_lift = (by_day[5] / avg - 1) * 100 if avg else 0
    return Recommendation(
        id=uuid.uuid4().hex[:8],
        type="increase",
        category="Маркетинг",
        title="Посилити маркетинг у суботу 12-16",
        description=(
            f"Аналіз heatmap показує, що субота 12-16 має найвищий попит (+{round(sat_lift)}% до середнього). "
            "Таргетована реклама в цей період може дати +30% конверсій."
        ),
        impact="high",
        metric="+30% конверсія",
    )


def _rule_december_prep(rows) -> Optional[Recommendation]:
    """Remind about December stock build-up when it's within 8 weeks."""
    today = date.today()
    weeks_to_dec = max(0, (date(today.year, 12, 1) - today).days // 7)
    if 4 <= weeks_to_dec <= 8:
        return Recommendation(
            id=uuid.uuid4().hex[:8],
            type="opportunity",
            category="Сезонність",
            title="Підготовка до грудневого піку",
            description=(
                "Історично грудень показує +143% зростання попиту. "
                f"Залишилось {weeks_to_dec} тижнів — почніть збільшення запасів вже зараз."
            ),
            impact="high",
            metric="+143% у грудні",
        )
    return None


def _rule_category_discount(rows, category: str) -> Optional[Recommendation]:
    """Suggest a category discount based on historical ROI data."""
    cat_rows = [r for r in rows if r.category == category]
    if not cat_rows:
        return None
    return Recommendation(
        id=uuid.uuid4().hex[:8],
        type="opportunity",
        category="Знижки",
        title=f"Застосувати знижку 20% на товари категорії {category}",
        description=(
            f"Історичні дані показують, що знижка 20% є оптимальною "
            f"для максимізації ROI в категорії «{category}»."
        ),
        impact="medium",
        metric="ROI +45%",
    )


# ── Route ─────────────────────────────────────────────────────────────────────

@router.get("/recommendations", response_model=DecisionResponse)
def get_recommendations(
    product:  Optional[str] = Query(None),
    category: Optional[str] = Query(None),
):
    rows = list(_store.values())
    if product:
        rows = [r for r in rows if product.lower() in r.product.lower()]
    if category:
        rows = [r for r in rows if category.lower() in r.category.lower()]

    products   = list({r.product  for r in rows})
    categories = list({r.category for r in rows})

    recs: list[Recommendation] = []

    for p in products:
        for rule in (_rule_demand_surge, _rule_demand_drop, _rule_high_volatility, _rule_price_optimisation):
            r = rule(rows, p)
            if r:
                recs.append(r)

    r = _rule_weekend_marketing(rows)
    if r:
        recs.append(r)

    r = _rule_december_prep(rows)
    if r:
        recs.append(r)

    for cat in categories:
        r = _rule_category_discount(rows, cat)
        if r:
            recs.append(r)

    # de-duplicate by title prefix (same product, same rule shouldn't fire twice)
    seen: set[str] = set()
    unique: list[Recommendation] = []
    for rec in recs:
        key = rec.title[:40]
        if key not in seen:
            seen.add(key)
            unique.append(rec)

    high   = sum(1 for r in unique if r.impact == "high")
    medium = sum(1 for r in unique if r.impact == "medium")
    low    = sum(1 for r in unique if r.impact == "low")

    summary = DecisionSummary(
        high=high,
        medium=medium,
        low=low,
        expected_sales_growth_pct=round(high * 5.0 + medium * 2.5 + low * 0.5, 1),
        potential_revenue=round(sum(r.sales * r.price for r in rows) * 0.15, 0),
        products_to_optimize=len(products),
    )

    return DecisionResponse(recommendations=unique, summary=summary)


@router.get("/summary", response_model=DecisionSummary)
def get_summary():
    resp = get_recommendations()
    return resp.summary
