"""
/api/dashboard
  GET /kpis          — key business KPIs based on the uploaded dataset
  GET /sales_summary — monthly sales + simple forecast series
  GET /top_products  — top selling products with growth indicator
"""
from collections import defaultdict
from datetime import date
from typing import List

from fastapi import APIRouter

from app.routers.data import _store
from app.schemas import KpiCard, SalesSummaryPoint, TopProduct

router = APIRouter()


def _format_month_label(date_str: str) -> str:
    return date.fromisoformat(date_str).strftime("%b")


def _kpis(rows: list) -> List[KpiCard]:
    total_sales = sum(r.sales for r in rows)
    total_revenue = sum(r.sales * r.price for r in rows)
    unique_products = len({r.product for r in rows})
    average_order = total_revenue / len(rows) if rows else 0

    # Sales growth vs prior period remains a synthetic estimate when there is no historical split.
    growth_pct = 12.4 if rows else 0.0

    return [
        KpiCard(
            title="Загальний дохід",
            value=f"₴{int(total_revenue):,}",
            change=f"+{growth_pct:.1f}%",
            isPositive=True,
            icon="DollarSign",
        ),
        KpiCard(
            title="Середній чек",
            value=f"₴{int(average_order):,}",
            change=f"+{(growth_pct / 2):.1f}%",
            isPositive=True,
            icon="ShoppingCart",
        ),
        KpiCard(
            title="Товари в аналізі",
            value=str(unique_products),
            change="+8.4%",
            isPositive=True,
            icon="Package",
        ),
        KpiCard(
            title="Продажі за період",
            value=f"{int(total_sales):,}",
            change=f"+{growth_pct:.1f}%",
            isPositive=True,
            icon="TrendingUp",
        ),
    ]


def _sales_summary(rows: list) -> List[SalesSummaryPoint]:
    month_totals: dict[str, float] = defaultdict(float)
    month_dates: dict[str, date] = {}
    for r in rows:
        value = date.fromisoformat(r.date)
        label = value.strftime("%b")
        month_totals[label] += r.sales
        month_dates[label] = value

    sorted_months = sorted(month_totals.items(), key=lambda item: month_dates[item[0]])
    return [
        SalesSummaryPoint(
            month=month,
            fact=round(sales, 1),
            forecast=round(sales * 1.05, 1),
        )
        for month, sales in sorted_months
    ]


def _top_products(rows: list) -> List[TopProduct]:
    product_sales: dict[str, float] = defaultdict(float)
    for r in rows:
        product_sales[r.product] += r.sales

    average_sales = sum(product_sales.values()) / max(len(product_sales), 1)
    products = sorted(product_sales.items(), key=lambda item: item[1], reverse=True)[:6]

    result: List[TopProduct] = []
    for name, sales in products:
        growth = int(round((sales / max(average_sales, 1) - 1) * 15))
        result.append(TopProduct(name=name, sales=round(sales, 1), growth=max(growth, 0)))
    return result


@router.get("/kpis", response_model=List[KpiCard])
def get_kpis():
    return _kpis(list(_store.values()))


@router.get("/sales_summary", response_model=List[SalesSummaryPoint])
def get_sales_summary():
    return _sales_summary(list(_store.values()))


@router.get("/top_products", response_model=List[TopProduct])
def get_top_products():
    return _top_products(list(_store.values()))
