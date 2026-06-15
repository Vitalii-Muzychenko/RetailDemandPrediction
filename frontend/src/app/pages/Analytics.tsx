import { useEffect, useState } from "react";
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, ScatterChart, Scatter } from "recharts";
import { Calendar, DollarSign, Percent, TrendingUp } from "lucide-react";

const API = {
  seasonality: "/api/analytics/seasonality",
  weekday: "/api/analytics/weekday",
  priceImpact: "/api/analytics/price-impact",
  discount: "/api/analytics/discount-effect",
  heatmap: "/api/analytics/heatmap",
};

export function Analytics() {
  const [seasonalityData, setSeasonalityData] = useState<any[]>([]);
  const [weekdayData, setWeekdayData] = useState<any[]>([]);
  const [priceImpactData, setPriceImpactData] = useState<any[]>([]);
  const [discountData, setDiscountData] = useState<any[]>([]);
  const [heatmapData, setHeatmapData] = useState<any[]>([]);

  useEffect(() => {
    const fetchAll = async () => {
      try {
        const [sRes, wRes, pRes, dRes, hRes] = await Promise.all([
          fetch(API.seasonality),
          fetch(API.weekday),
          fetch(API.priceImpact),
          fetch(API.discount),
          fetch(API.heatmap),
        ]);

        if (!sRes.ok || !wRes.ok || !pRes.ok || !dRes.ok || !hRes.ok) {
          throw new Error("Failed to fetch analytics data");
        }

        const s = await sRes.json();
        const w = await wRes.json();
        const p = await pRes.json();
        const d = await dRes.json();
        const h = await hRes.json();

        setSeasonalityData(s || []);
        setWeekdayData(w || []);
        setPriceImpactData(p || []);
        setDiscountData(d || []);
        setHeatmapData(h || []);
      } catch (error) {
        console.error(error);
      }
    };

    fetchAll();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Аналітика даних</h2>
        <p className="text-slate-400 mt-1">Глибокий аналіз факторів впливу на попит</p>
      </div>

      {/* Key Insights */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <div className="flex items-center gap-3 mb-2">
            <Calendar className="w-5 h-5 text-blue-500" />
            <span className="text-slate-400">Пік сезону</span>
          </div>
          <div className="text-2xl font-bold">Грудень</div>
          <div className="text-sm text-green-500 mt-1">+143% до середнього</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <div className="flex items-center gap-3 mb-2">
            <TrendingUp className="w-5 h-5 text-blue-500" />
            <span className="text-slate-400">Найкращий день</span>
          </div>
          <div className="text-2xl font-bold">Субота</div>
          <div className="text-sm text-green-500 mt-1">+86% до середнього</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <div className="flex items-center gap-3 mb-2">
            <DollarSign className="w-5 h-5 text-blue-500" />
            <span className="text-slate-400">Оптимальна ціна</span>
          </div>
          <div className="text-2xl font-bold">₴1800</div>
          <div className="text-sm text-slate-400 mt-1">Баланс ціна/попит</div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <div className="flex items-center gap-3 mb-2">
            <Percent className="w-5 h-5 text-blue-500" />
            <span className="text-slate-400">Ефект знижки</span>
          </div>
          <div className="text-2xl font-bold">20%</div>
          <div className="text-sm text-green-500 mt-1">+180% продажів</div>
        </div>
      </div>

      {/* Seasonality Analysis */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Сезонність (по місяцях)</h3>
          <ResponsiveContainer width="100%" height={300}>
            <LineChart data={seasonalityData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="month" stroke="#94a3b8" />
              <YAxis stroke="#94a3b8" />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px' }}
              />
              <Line key="seasonality-line" type="monotone" dataKey="sales" stroke="#3b82f6" strokeWidth={2} name="Продажі" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Попит за днями тижня</h3>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={weekdayData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
              <XAxis dataKey="day" stroke="#94a3b8" />
              <YAxis stroke="#94a3b8" />
              <Tooltip
                contentStyle={{ backgroundColor: '#1e293b', border: '1px solid #334155', borderRadius: '8px' }}
              />
              <Bar dataKey="sales" fill="#82ca9d" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="card p-4">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold">Вплив ціни</h3>
              <p className="text-sm text-slate-400">Як зміни ціни впливають на попит</p>
            </div>
            <DollarSign />
          </div>
          <ResponsiveContainer width="100%" height={150}>
            <ScatterChart>
              <CartesianGrid />
              <XAxis dataKey="price" name="price" />
              <YAxis dataKey="demand" name="demand" />
              <Tooltip cursor={{ strokeDasharray: "3 3" }} />
              <Scatter name="Price vs Demand" data={priceImpactData} fill="#8884d8" />
            </ScatterChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold">Ефект знижок</h3>
              <p className="text-sm text-slate-400">Як знижки впливають на продажі</p>
            </div>
            <Percent />
          </div>
          <ResponsiveContainer width="100%" height={150}>
            <LineChart data={discountData}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="discount" />
              <YAxis />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="sales" stroke="#ff7300" />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="card p-4 col-span-1 md:col-span-3">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-lg font-semibold">Теплова мапа активності</h3>
              <p className="text-sm text-slate-400">Пікова активність по днях та годинах</p>
            </div>
            <Calendar />
          </div>
          <div className="overflow-auto">
            <table className="w-full text-sm table-auto">
              <thead>
                <tr>
                  <th>Проміжок</th>
                  <th>Пн</th>
                  <th>Вт</th>
                  <th>Ср</th>
                  <th>Чт</th>
                  <th>Пт</th>
                  <th>Сб</th>
                  <th>Нд</th>
                </tr>
              </thead>
              <tbody>
                {heatmapData.map((row: any) => (
                  <tr key={row.id}>
                    <td className="px-2 py-1">{row.hour}</td>
                    <td className="px-2 py-1">{row.Mon}</td>
                    <td className="px-2 py-1">{row.Tue}</td>
                    <td className="px-2 py-1">{row.Wed}</td>
                    <td className="px-2 py-1">{row.Thu}</td>
                    <td className="px-2 py-1">{row.Fri}</td>
                    <td className="px-2 py-1">{row.Sat}</td>
                    <td className="px-2 py-1">{row.Sun}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
