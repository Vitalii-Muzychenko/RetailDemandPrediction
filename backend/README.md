# Demand Forecasting — FastAPI Backend

## Setup

```bash
pip install -r requirements.txt
```

Copy your trained model files into the same directory as `main.py`:

```
backend/
├── main.py
├── models.py
├── requirements.txt
├── global_xgb_model.pkl        ← your XGBoost model
├── global_lgbm_model.pkl       ← your LightGBM model
├── sarimax_model.pkl           ← your SARIMAX model
├── routers/
│   ├── data.py
│   ├── forecast.py
│   ├── analytics.py
│   └── decisions.py
└── schemas/
    └── __init__.py
```

Alternatively, set the `MODEL_DIR` environment variable to the directory containing the pkl files.

## Run

```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

Interactive API docs: http://localhost:8000/docs

---

## Endpoints

### Data Management — `/api/data`

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/upload` | Upload a CSV file (multipart/form-data, field: `file`) |
| `GET`  | `/rows` | List rows (`?product=`, `?category=`, `?date_from=`, `?date_to=`) |
| `POST` | `/rows` | Add a single row as JSON |
| `DELETE` | `/rows/{id}` | Delete a row |
| `GET`  | `/export` | Download all rows as `data_export.csv` |

**CSV format:** `Date,Product,Category,Sales,Price` (date: YYYY-MM-DD)

---

### Forecasting — `/api/forecast`

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/products` | List distinct product names |
| `GET`  | `/categories` | List distinct categories |
| `POST` | `/predict` | Run forecast |

**POST `/predict` body:**
```json
{
  "product": "Ноутбук Lenovo",
  "category": "Електроніка",
  "period": "Тиждень",
  "steps": 5,
  "show_arima": true
}
```

**Response** includes `series[]` with `date / actual / xgboost / lgbm / arima` fields,
plus `xgb_metrics` and `lgbm_metrics` (MAE / RMSE / MAPE).

> **Note on features:** The models are called with 6 calendar features:
> `day_of_week`, `day_of_month`, `month`, `week_of_year`, `quarter`, `is_weekend`.
> If your models were trained with different features, edit `_make_features()` in `routers/forecast.py`.

---

### Analytics — `/api/analytics`

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/overview` | All chart data in one call (`?product=`, `?category=`) |
| `GET`  | `/seasonality` | Monthly sales totals |
| `GET`  | `/weekday` | Sales by day of week |
| `GET`  | `/price-impact` | Price vs demand scatter |
| `GET`  | `/discount-effect` | Discount % → sales lift curve |
| `GET`  | `/heatmap` | Day × hour demand grid |

---

### Decision Support — `/api/decisions`

| Method | Path | Description |
|--------|------|-------------|
| `GET`  | `/recommendations` | AI recommendations (`?product=`, `?category=`) |
| `GET`  | `/summary` | Impact counts + KPIs only |

---

## Connecting to the Frontend

In each `.tsx` component, replace the hard-coded arrays with `fetch` calls. Example for **Forecasting.tsx**:

```ts
const res = await fetch("http://localhost:8000/api/forecast/predict", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ product: selectedProduct, category: selectedCategory, period: selectedPeriod, steps: 5 }),
});
const data: ForecastResponse = await res.json();
setForecastData(data.series);
```

For **DataInput.tsx**, replace the mock `_store` with `/api/data/rows` (GET) and call `/api/data/upload` from `handleFileUpload`.

## Model feature contract

If your pkl models were trained with additional features (e.g. lag values, moving averages, product embeddings), extend `_make_features()` in `routers/forecast.py` and pass a `DataRow` or `rows` list in so those lags can be computed from the stored data.
