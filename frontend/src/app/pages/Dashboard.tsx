import { useEffect, useState } from "react";
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from "recharts";
import { TrendingUp, TrendingDown, DollarSign, Package, ShoppingCart } from "lucide-react";

const ICON_MAP = {
  TrendingUp,
  TrendingDown,
  DollarSign,
  Package,
  ShoppingCart,
};

const API = {
  kpis: "/api/dashboard/kpis",
  sales: "/api/dashboard/sales_summary",
  topProducts: "/api/dashboard/top_products",
};

export function Dashboard() {
  const [kpiData, setKpiData] = useState<any[]>([]);
  const [salesData, setSalesData] = useState<any[]>([]);
  const [topProducts, setTopProducts] = useState<any[]>([]);

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const [kRes, sRes, pRes] = await Promise.all([
          fetch(API.kpis),
          fetch(API.sales),
          fetch(API.topProducts),
        ]);
        if (!kRes.ok || !sRes.ok || !pRes.ok) throw new Error("Failed to fetch dashboard data");
        const k = await kRes.json();
        const s = await sRes.json();
        const p = await pRes.json();
        setKpiData(k || []);
        setSalesData(s || []);
        setTopProducts(p || []);
      } catch (err) {
        console.error(err);
      }
    };

    fetchAll();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Dashboard</h2>
        <p className="text-slate-400 mt-1">Огляд системи та ключові показники</p>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpiData.map((kpi) => {
          const Icon = ICON_MAP[kpi.icon as keyof typeof ICON_MAP] ?? TrendingUp;
          return (
            <div key={kpi.title} className="bg-slate-900 border border-slate-800 rounded-lg p-6">
              <div className="flex items-center justify-between mb-4">
                <div className="p-2 bg-blue-500/10 rounded-lg">
                  <Icon className="w-6 h-6 text-blue-500" />
                </div>
                <div className={`flex items-center gap-1 text-sm ${kpi.isPositive ? 'text-green-500' : 'text-red-500'}`}>
                  {kpi.isPositive ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
                  <span>{kpi.change}</span>
                </div>
              </div>
              <div className="text-2xl font-bold">{kpi.value}</div>
              <div className="text-sm text-slate-400 mt-1">{kpi.title}</div>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Sales vs Forecast */}
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Продажі vs Прогноз</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={salesData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="month" stroke="#94a3b8" />
              <YAxis stroke="#94a3b8" />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px' }}
              />
              <Legend />
              <Line key="fact-line" type="monotone" dataKey="fact" stroke="#3b82f6" name="Фактичні" strokeWidth={2} />
              <Line key="forecast-line" type="monotone" dataKey="forecast" stroke="#10b981" name="Прогноз" strokeWidth={2} strokeDasharray="5 5" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        {/* Top Products */}
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Топ товарів за продажами</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={topProducts} layout="vertical">
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis type="number" stroke="#94a3b8" />
              <YAxis type="category" dataKey="name" stroke="#94a3b8" width={150} />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px' }}
              />
              <Bar key="sales-bar" dataKey="sales" fill="#3b82f6" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Top Products Table */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        <h3 className="text-xl font-semibold mb-4">Товари з найбільшим зростанням</h3>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-slate-800">
                <th className="text-left py-3 px-4 text-slate-400 font-medium">Товар</th>
                <th className="text-right py-3 px-4 text-slate-400 font-medium">Продажі</th>
                <th className="text-right py-3 px-4 text-slate-400 font-medium">Зростання</th>
              </tr>
            </thead>
            <tbody>
              {topProducts.map((product, index) => (
                <tr key={index} className="border-b border-slate-800 hover:bg-slate-800/50">
                  <td className="py-3 px-4">{product.name}</td>
                  <td className="text-right py-3 px-4">{product.sales.toLocaleString()}</td>
                  <td className="text-right py-3 px-4">
                    <span className="inline-flex items-center gap-1 text-green-500">
                      <TrendingUp className="w-4 h-4" />
                      {product.growth}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
