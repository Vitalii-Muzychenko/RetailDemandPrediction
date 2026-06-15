import { Link } from "react-router";
import { Home, Search } from "lucide-react";

export function NotFound() {
  return (
    <div className="flex items-center justify-center min-h-[60vh]">
      <div className="text-center">
        <Search className="w-24 h-24 mx-auto mb-6 text-slate-600" />
        <h1 className="text-6xl font-bold text-slate-300 mb-4">404</h1>
        <h2 className="text-2xl font-semibold mb-2">Сторінку не знайдено</h2>
        <p className="text-slate-400 mb-8">
          Вибачте, сторінка, яку ви шукаєте, не існує.
        </p>
        <Link
          to="/"
          className="inline-flex items-center gap-2 px-6 py-3 bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors"
        >
          <Home className="w-5 h-5" />
          Повернутися на головну
        </Link>
      </div>
    </div>
  );
}
