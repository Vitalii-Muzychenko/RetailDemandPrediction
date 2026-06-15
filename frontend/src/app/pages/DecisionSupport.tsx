import { useEffect, useState } from "react";
import { TrendingUp, TrendingDown, AlertTriangle, CheckCircle, Lightbulb, ShoppingCart, DollarSign, Package } from "lucide-react";

interface Recommendation {
  id: string;
  type: "increase" | "decrease" | "warning" | "opportunity";
  category: string;
  title: string;
  description: string;
  impact: "high" | "medium" | "low";
  metric?: string;
}

interface DecisionSummary {
  high: number;
  medium: number;
  low: number;
  expected_sales_growth_pct: number;
  potential_revenue: number;
  products_to_optimize: number;
}

const API = {
  recommendations: "/api/decisions/recommendations",
};

const iconMap = {
  increase: TrendingUp,
  decrease: TrendingDown,
  warning: AlertTriangle,
  opportunity: Lightbulb,
};

const colorMap = {
  increase: "text-green-500 bg-green-500/10 border-green-500/20",
  decrease: "text-blue-500 bg-blue-500/10 border-blue-500/20",
  warning: "text-yellow-500 bg-yellow-500/10 border-yellow-500/20",
  opportunity: "text-purple-500 bg-purple-500/10 border-purple-500/20",
};

const impactMap = {
  high: { label: "Високий вплив", color: "text-red-400" },
  medium: { label: "Середній вплив", color: "text-yellow-400" },
  low: { label: "Низький вплив", color: "text-green-400" },
};

export function DecisionSupport() {
  const [recommendationsState, setRecommendationsState] = useState<Recommendation[]>([]);
  const [summary, setSummary] = useState<DecisionSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const res = await fetch(API.recommendations);
        if (!res.ok) throw new Error(`Decision support API error: ${res.status}`);

        const data = await res.json();
        setRecommendationsState(data.recommendations || []);
        setSummary(data.summary || null);
      } catch (err) {
        console.error(err);
        setError(err instanceof Error ? err.message : "Unable to load decision support data");
      }
    };

    fetchData();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Система підтримки рішень</h2>
        <p className="text-slate-400 mt-1">AI-рекомендації на основі аналізу та прогнозування</p>
      </div>

      {error && (
        <div className="text-red-400">Помилка: {error}</div>
      )}

      {/* Stats — derived from the same /recommendations response's `summary` */}
      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
            <div className="flex items-center gap-3 mb-2">
              <TrendingUp className="w-6 h-6 text-green-500" />
              <span className="text-slate-400 text-sm">Очікуване зростання продажів</span>
            </div>
            <div className="text-3xl font-bold">+{summary.expected_sales_growth_pct}%</div>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
            <div className="flex items-center gap-3 mb-2">
              <DollarSign className="w-6 h-6 text-blue-500" />
              <span className="text-slate-400 text-sm">Потенційний дохід</span>
            </div>
            <div className="text-3xl font-bold">₴{summary.potential_revenue.toLocaleString()}</div>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
            <div className="flex items-center gap-3 mb-2">
              <Package className="w-6 h-6 text-purple-500" />
              <span className="text-slate-400 text-sm">Товарів для оптимізації</span>
            </div>
            <div className="text-3xl font-bold">{summary.products_to_optimize}</div>
          </div>

          <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
            <div className="flex items-center gap-3 mb-2">
              <AlertTriangle className="w-6 h-6 text-red-400" />
              <span className="text-slate-400 text-sm">Рекомендацій з високим впливом</span>
            </div>
            <div className="text-3xl font-bold">{summary.high}</div>
          </div>
        </div>
      )}

      {/* Recommendations */}
      <div className="space-y-4">
        {recommendationsState.map((rec) => {
          const Icon = iconMap[rec.type];
          const impactInfo = impactMap[rec.impact];

          return (
            <div
              key={rec.id}
              className={`border rounded-lg p-6 ${colorMap[rec.type]}`}
            >
              <div className="flex items-start gap-4">
                <div className={`p-3 rounded-lg ${colorMap[rec.type]}`}>
                  <Icon className="w-6 h-6" />
                </div>

                <div className="flex-1">
                  <div className="flex items-start justify-between mb-2">
                    <div>
                      <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                        {rec.category}
                      </span>
                      <h3 className="text-lg font-semibold mt-1">{rec.title}</h3>
                    </div>
                    <span className={`text-xs font-medium ${impactInfo.color}`}>
                      {impactInfo.label}
                    </span>
                  </div>

                  <p className="text-slate-300 mb-3">{rec.description}</p>

                  {rec.metric && (
                    <div className="inline-flex items-center gap-2 bg-slate-900/50 px-3 py-1 rounded-full text-sm">
                      <TrendingUp className="w-4 h-4" />
                      <span className="font-medium">{rec.metric}</span>
                    </div>
                  )}
                </div>
              </div>
            </div>
          );
        })}

        {recommendationsState.length === 0 && !error && (
          <div className="text-center py-12 text-slate-400">
            <CheckCircle className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>Немає рекомендацій. Завантажте дані у розділі «Управління даними».</p>
          </div>
        )}
      </div>

      {/* Action Summary */}
      {summary && (
        <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
          <h3 className="text-xl font-semibold mb-4">Резюме дій</h3>

          <div className="space-y-3">
            <div className="flex items-center justify-between p-3 bg-slate-800 rounded-lg">
              <span className="text-slate-300">Рекомендацій з високим впливом</span>
              <span className="font-bold text-red-400">{summary.high}</span>
            </div>

            <div className="flex items-center justify-between p-3 bg-slate-800 rounded-lg">
              <span className="text-slate-300">Рекомендацій з середнім впливом</span>
              <span className="font-bold text-yellow-400">{summary.medium}</span>
            </div>

            <div className="flex items-center justify-between p-3 bg-slate-800 rounded-lg">
              <span className="text-slate-300">Рекомендацій з низьким впливом</span>
              <span className="font-bold text-green-400">{summary.low}</span>
            </div>
          </div>

          <div className="mt-6 bg-blue-500/10 border border-blue-500/20 rounded-lg p-4">
            <p className="text-sm text-blue-400">
              💡 Пріоритизуйте виконання рекомендацій з високим впливом для максимального покращення показників.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}