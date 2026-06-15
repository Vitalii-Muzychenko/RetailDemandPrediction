import { useEffect, useMemo, useState, useContext } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, Area, AreaChart } from "recharts";
import { Download, Calendar, Package } from "lucide-react";
import DataContext from "../context/DataContext";

interface ForecastRow {
  id: string;
  date: string;
  actual?: number | null;
  xgboost?: number | null;
  lgbm?: number | null;
  arima?: number | null;
}

interface ForecastResponse {
  series: ForecastRow[];
}

const periods = ["Тиждень", "Місяць"];

// Number of future points to request per period — keeps the forecast
// horizon (and therefore the chart) visibly different between filters.
const STEPS_BY_PERIOD: Record<string, number> = {
  "Тиждень": 6,  // next 6 weeks
  "Місяць": 6,   // next 6 months
};

const API_BASE = "http://localhost:8000/api";

export function Forecasting() {
    // product -> category, loaded from the uploaded data
    const [productCategoryMap, setProductCategoryMap] = useState<Record<string, string>>({});
    // category -> products in that category
    const [productsByCategory, setProductsByCategory] = useState<Record<string, string[]>>({});
    const [categories, setCategories] = useState<string[]>([]);
    const [optionsLoading, setOptionsLoading] = useState(true);
  
    // consume uploaded data from context
    const dataContext = useContext(DataContext);

  const [selectedProduct, setSelectedProduct] = useState<string>("");
  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [selectedPeriod, setSelectedPeriod] = useState(periods[0]);
  const [showArima, setShowArima] = useState(true);
  const [forecastData, setForecastData] = useState<ForecastRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Load the product <-> category relationships from the uploaded dataset
  useEffect(() => {
    // Build product/category options from uploaded rows in context
    const buildFromRows = () => {
      setOptionsLoading(true);
      try {
        const rows = dataContext?.rows || [];
        const map: Record<string, string> = {};
        for (const r of rows) {
          map[r.product] = r.category;
        }

        const byCategory: Record<string, string[]> = {};
        for (const [product, category] of Object.entries(map)) {
          if (!byCategory[category]) byCategory[category] = [];
          byCategory[category].push(product);
        }
        for (const cat of Object.keys(byCategory)) byCategory[cat].sort();

        const cats = Object.keys(byCategory).sort();

        setProductCategoryMap(map);
        setProductsByCategory(byCategory);
        setCategories(cats);

        if (cats.length > 0) {
          const firstCategory = cats[0];
          setSelectedCategory(firstCategory);
          setSelectedProduct(byCategory[firstCategory][0]);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load products/categories");
      } finally {
        setOptionsLoading(false);
      }
    };

    buildFromRows();
  }, [dataContext?.rows]);

  // Selecting a category narrows the product list to that category
  const handleCategoryChange = (category: string) => {
    setSelectedCategory(category);
    const productsInCategory = productsByCategory[category] || [];
    if (productsInCategory.length > 0 && !productsInCategory.includes(selectedProduct)) {
      setSelectedProduct(productsInCategory[0]);
    }
  };

  // Selecting a product updates the category to match it
  const handleProductChange = (product: string) => {
    setSelectedProduct(product);
    const category = productCategoryMap[product];
    if (category) setSelectedCategory(category);
  };

  const availableProducts = productsByCategory[selectedCategory] || [];

  // Fetch the forecast once a product & category are selected
  useEffect(() => {
    if (!selectedProduct || !selectedCategory) return;

    const fetchForecast = async () => {
      setLoading(true);
      setError(null);

      try {
        const res = await fetch(`${API_BASE}/forecast/predict`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            product: selectedProduct,
            category: selectedCategory,
            period: selectedPeriod,
            steps: STEPS_BY_PERIOD[selectedPeriod] ?? 5,
            show_arima: showArima,
          }),
        });

        if (!res.ok) {
          throw new Error(`Forecast API error: ${res.status}`);
        }

        const data: ForecastResponse = await res.json();
        setForecastData(data.series);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load forecast data");
      } finally {
        setLoading(false);
      }
    };

    fetchForecast();
  }, [selectedProduct, selectedCategory, selectedPeriod, showArima]);

  // Trim the historical portion shown on the chart so the forecast
  // (future points, where `actual` is null) always occupies at least
  // one third of the displayed dates — i.e. historical points shown
  // are capped at 2x the number of forecast points.
  const chartData = useMemo(() => {
    const futurePoints = forecastData.filter(d => d.actual === null || d.actual === undefined);
    const historicalPoints = forecastData.filter(d => d.actual !== null && d.actual !== undefined);

    if (futurePoints.length === 0) {
      return historicalPoints;
    }

    const maxHistorical = futurePoints.length * 2;
    const trimmedHistorical = historicalPoints.length > maxHistorical
      ? historicalPoints.slice(historicalPoints.length - maxHistorical)
      : historicalPoints;

    return [...trimmedHistorical, ...futurePoints];
  }, [forecastData]);

  const handleDownload = () => {
    const csv = "Date,Actual,XGBoost Forecast,LightGBM Forecast,ARIMA Forecast\n" +
      forecastData.map(d => `${d.date},${d.actual ?? ''},${d.xgboost ?? ''},${d.lgbm ?? ''},${d.arima ?? ''}`).join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'forecast.csv';
    a.click();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Прогнозування попиту</h2>
        <p className="text-slate-400 mt-1">ML-прогнозування на основі XGBoost та ARIMA</p>
      </div>

      {/* Controls */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        {optionsLoading ? (
          <div className="text-slate-400 text-sm">Завантаження списку товарів...</div>
        ) : categories.length === 0 ? (
          <div className="text-slate-400 text-sm">
            Дані відсутні. Завантажте CSV у розділі «Дані», щоб побачити товари та категорії.
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {/* Category Selection */}
              <div>
                <label className="flex items-center gap-2 text-sm text-slate-400 mb-2">
                  <Package className="w-4 h-4" />
                  Категорія
                </label>
                <select
                  value={selectedCategory}
                  onChange={(e) => handleCategoryChange(e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
                >
                  {categories.map(category => (
                    <option key={category} value={category}>{category}</option>
                  ))}
                </select>
              </div>

              {/* Product Selection */}
              <div>
                <label className="flex items-center gap-2 text-sm text-slate-400 mb-2">
                  <Package className="w-4 h-4" />
                  Товар
                </label>
                <select
                  value={selectedProduct}
                  onChange={(e) => handleProductChange(e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
                >
                  {availableProducts.map(product => (
                    <option key={product} value={product}>{product}</option>
                  ))}
                </select>
              </div>

              {/* Period Selection */}
              <div>
                <label className="flex items-center gap-2 text-sm text-slate-400 mb-2">
                  <Calendar className="w-4 h-4" />
                  Період
                </label>
                <select
                  value={selectedPeriod}
                  onChange={(e) => setSelectedPeriod(e.target.value)}
                  className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
                >
                  {periods.map(period => (
                    <option key={period} value={period}>{period}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Model Toggle */}
            <div className="mt-4 flex items-center gap-4">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={showArima}
                  onChange={(e) => setShowArima(e.target.checked)}
                  className="w-4 h-4 rounded"
                />
                <span className="text-sm">Показати ARIMA для порівняння</span>
              </label>

              <button
                onClick={handleDownload}
                className="ml-auto flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors"
              >
                <Download className="w-4 h-4" />
                Завантажити CSV
              </button>
            </div>
          </>
        )}
      </div>

      {loading && (
        <div className="text-slate-300">Завантаження прогнозу...</div>
      )}

      {error && (
        <div className="text-red-400">Помилка: {error}</div>
      )}

      {/* Forecast Chart */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        <h3 className="text-xl font-semibold mb-4">Прогноз попиту</h3>
        <ResponsiveContainer width="100%" height={400}>
          <AreaChart data={chartData}>
            <defs>
              <linearGradient id="forecastColorActual" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="forecastColorXGBoost" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#10b981" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="forecastColorLGBM" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#a855f7" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#a855f7" stopOpacity={0}/>
              </linearGradient>
              <linearGradient id="forecastColorARIMA" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3}/>
                <stop offset="95%" stopColor="#f59e0b" stopOpacity={0}/>
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
            <XAxis dataKey="date" stroke="#94a3b8" />
            <YAxis stroke="#94a3b8" />
            <Tooltip
              contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px' }}
            />
            <Legend />
            <Area
              key="actual-area"
              type="monotone"
              dataKey="actual"
              stroke="#3b82f6"
              fill="url(#forecastColorActual)"
              name="Історичні дані"
              strokeWidth={2}
              connectNulls={false}
            />
            <Area
              key="xgboost-area"
              type="monotone"
              dataKey="xgboost"
              stroke="#10b981"
              fill="url(#forecastColorXGBoost)"
              name="XGBoost Прогноз"
              strokeWidth={2}
              strokeDasharray="5 5"
              connectNulls={false}
            />
            <Area
              key="lgbm-area"
              type="monotone"
              dataKey="lgbm"
              stroke="#a855f7"
              fill="url(#forecastColorLGBM)"
              name="LightGBM Прогноз"
              strokeWidth={2}
              strokeDasharray="5 5"
              connectNulls={false}
            />
            {showArima && (
              <Area
                key="arima-area"
                type="monotone"
                dataKey="arima"
                stroke="#f59e0b"
                fill="url(#forecastColorARIMA)"
                name="ARIMA Прогноз"
                strokeWidth={2}
                strokeDasharray="3 3"
                connectNulls={false}
              />
            )}
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Метрики XGBoost</h3>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-slate-400">MAE (Mean Absolute Error)</span>
              <span className="text-2xl font-bold text-green-500">12.4</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-400">RMSE (Root Mean Squared Error)</span>
              <span className="text-2xl font-bold text-green-500">18.7</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-slate-400">MAPE (Mean Absolute % Error)</span>
              <span className="text-2xl font-bold text-green-500">4.2%</span>
            </div>
          </div>
        </div>

        {showArima && (
          <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
            <h3 className="text-xl font-semibold mb-4">Метрики ARIMA</h3>
            <div className="space-y-3">
              <div className="flex justify-between items-center">
                <span className="text-slate-400">MAE (Mean Absolute Error)</span>
                <span className="text-2xl font-bold text-amber-500">15.8</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">RMSE (Root Mean Squared Error)</span>
                <span className="text-2xl font-bold text-amber-500">22.3</span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-400">MAPE (Mean Absolute % Error)</span>
                <span className="text-2xl font-bold text-amber-500">5.6%</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}