import { ChangeEvent, useEffect, useMemo, useState, useContext } from "react";
import { Upload, FileText, CheckCircle, AlertCircle, Plus, Trash2, X, ChevronLeft, ChevronRight } from "lucide-react";
import DataContext from "../context/DataContext";

interface DataRow {
  id: string;
  date: string;
  product: string;
  category: string;
  sales: number;
  price: number;
}

interface UploadResponse {
  // backend returns `{ inserted: int, rows: DataRow[] }` but some clients
  // may expect `{ success: boolean }` — accept both shapes.
  success?: boolean;
  inserted?: number;
  rows?: DataRow[];
  message?: string;
}

interface ColumnFilters {
  date: string;
  product: string;
  category: string;
  salesMin: string;
  salesMax: string;
  priceMin: string;
  priceMax: string;
}

const EMPTY_FILTERS: ColumnFilters = {
  date: "",
  product: "",
  category: "",
  salesMin: "",
  salesMax: "",
  priceMin: "",
  priceMax: "",
};

const PAGE_SIZE_OPTIONS = [10, 25, 50, 100];

export function DataInput() {
  const { rows, setRows } = useContext(DataContext);
  const [data, setData] = useState<DataRow[]>(rows || []);
  const [uploadStatus, setUploadStatus] = useState<"idle" | "success" | "error">("idle");
  const [uploadMessage, setUploadMessage] = useState<string>("");
  const [newRow, setNewRow] = useState<Partial<DataRow>>({});

  // ── Filters & pagination state ──────────────────────────────────────────
  const [filters, setFilters] = useState<ColumnFilters>(EMPTY_FILTERS);
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);

  useEffect(() => {
    const loadRows = async () => {
      try {
        const res = await fetch("/api/data/rows");
        if (!res.ok) {
          throw new Error(`Data fetch error: ${res.status}`);
        }

        const rowsResp: DataRow[] = await res.json();
        setData(rowsResp);
        setRows(rowsResp);
      } catch (err) {
        setUploadStatus("error");
        setUploadMessage(err instanceof Error ? err.message : "Unable to load data rows");
        setTimeout(() => {
          setUploadStatus("idle");
          setUploadMessage("");
        }, 4000);
      }
    };

    loadRows();
  }, []);

  const handleFileUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const isCsv = file.name.toLowerCase().endsWith(".csv") || file.type === "text/csv";
    if (!isCsv) {
      setUploadStatus("error");
      setUploadMessage("Файл має бути у форматі CSV.");
      setTimeout(() => setUploadStatus("idle"), 3000);
      return;
    }

    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("/api/data/upload", {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        throw new Error(`Upload failed: ${res.status}`);
      }

      const response: UploadResponse = await res.json();

      // If backend explicitly signals failure, surface it
      if (response.success === false) {
        throw new Error(response.message || "Upload failed");
      }

      // Preferred: server returns rows directly
      if (response.rows && response.rows.length > 0) {
        setData(response.rows);
        setRows(response.rows);
      } else if (response.inserted && response.inserted > 0) {
        // Fallback: reload rows from the server
        const r = await fetch("/api/data/rows");
          if (r.ok) {
            const rowsResp: DataRow[] = await r.json();
            setData(rowsResp);
            setRows(rowsResp);
          }
      }

      setUploadStatus("success");
      setUploadMessage("Файл успішно завантажено!");
    } catch (err) {
      setUploadStatus("error");
      setUploadMessage(err instanceof Error ? err.message : "Помилка завантаження файлу");
      setTimeout(() => {
        setUploadStatus("idle");
        setUploadMessage("");
      }, 3000);
    } finally {
      // keep the message visible until the timeout clears it
    }
  };

  const handleAddRow = () => {
    if (!newRow.date || !newRow.product || !newRow.category || newRow.sales == null || newRow.price == null) {
      return;
    }

    const row: DataRow = {
      id: `manual-${Date.now()}`,
      date: newRow.date,
      product: newRow.product,
      category: newRow.category,
      sales: newRow.sales,
      price: newRow.price,
    };
    const next = [...data, row];
    setData(next);
    setRows(next);
    setNewRow({});
  };

  const handleDeleteRow = (id: string) => {
    const next = data.filter(row => row.id !== id);
    setData(next);
    setRows(next);
  };

  const handleExport = () => {
    const csv = "Date,Product,Category,Sales,Price\n" +
      data.map(row => `${row.date},${row.product},${row.category},${row.sales},${row.price}`).join("\n");

    const blob = new Blob([csv], { type: "text/csv" });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "data_export.csv";
    a.click();
  };

  // ── Filtering ────────────────────────────────────────────────────────────

  const categoryOptions = useMemo(
    () => Array.from(new Set(data.map(row => row.category))).filter(Boolean).sort(),
    [data]
  );

  const filteredData = useMemo(() => {
    return data.filter(row => {
      if (filters.date && !row.date.toLowerCase().includes(filters.date.toLowerCase())) {
        return false;
      }
      if (filters.product && !row.product.toLowerCase().includes(filters.product.toLowerCase())) {
        return false;
      }
      if (filters.category && row.category !== filters.category) {
        return false;
      }
      if (filters.salesMin !== "" && row.sales < Number(filters.salesMin)) {
        return false;
      }
      if (filters.salesMax !== "" && row.sales > Number(filters.salesMax)) {
        return false;
      }
      if (filters.priceMin !== "" && row.price < Number(filters.priceMin)) {
        return false;
      }
      if (filters.priceMax !== "" && row.price > Number(filters.priceMax)) {
        return false;
      }
      return true;
    });
  }, [data, filters]);

  const hasActiveFilters = Object.values(filters).some(v => v !== "");

  // ── Pagination ───────────────────────────────────────────────────────────

  const totalPages = Math.max(1, Math.ceil(filteredData.length / pageSize));

  // Reset to page 1 whenever the filters (or page size) change
  useEffect(() => {
    setCurrentPage(1);
  }, [filters, pageSize]);

  // Keep current page within bounds if the dataset shrinks (e.g. row deleted)
  useEffect(() => {
    setCurrentPage(p => Math.min(Math.max(1, p), totalPages));
  }, [totalPages]);

  const paginatedData = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return filteredData.slice(start, start + pageSize);
  }, [filteredData, currentPage, pageSize]);

  const updateFilter = (key: keyof ColumnFilters, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value }));
  };

  const clearFilters = () => setFilters(EMPTY_FILTERS);

  const filterInputClass =
    "w-full bg-slate-800 border border-slate-700 rounded px-2 py-1 text-xs text-slate-100 placeholder:text-slate-500";

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-3xl font-bold">Управління даними</h2>
        <p className="text-slate-400 mt-1">Завантаження та редагування даних для аналізу</p>
      </div>

      {/* Upload Section */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        <h3 className="text-xl font-semibold mb-4">Завантаження CSV</h3>

        <div className="border-2 border-dashed border-slate-700 rounded-lg p-8 text-center hover:border-blue-500 transition-colors">
          <label className="cursor-pointer block">
            <input
              type="file"
              accept=".csv"
              onChange={handleFileUpload}
              className="hidden"
            />
            <Upload className="w-12 h-12 mx-auto mb-4 text-slate-400" />
            <p className="text-lg mb-2">Перетягніть CSV файл сюди або клікніть для вибору</p>
            <p className="text-sm text-slate-400">Формат: Date, Product, Category, Sales, Price</p>
          </label>
        </div>

        {uploadStatus === "success" && (
          <div className="mt-4 flex items-center gap-2 text-green-500 bg-green-500/10 px-4 py-3 rounded-lg">
            <CheckCircle className="w-5 h-5" />
            <span>{uploadMessage || "Файл успішно завантажено!"}</span>
          </div>
        )}

        {uploadStatus === "error" && (
          <div className="mt-4 flex items-center gap-2 text-red-500 bg-red-500/10 px-4 py-3 rounded-lg">
            <AlertCircle className="w-5 h-5" />
            <span>{uploadMessage || "Помилка завантаження файлу."}</span>
          </div>
        )}
      </div>

      {/* Manual Entry */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        <h3 className="text-xl font-semibold mb-4">Додати запис вручну</h3>

        <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
          <input
            type="date"
            value={newRow.date || ""}
            onChange={(e) => setNewRow({ ...newRow, date: e.target.value })}
            placeholder="Дата"
            className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
          />

          <input
            type="text"
            value={newRow.product || ""}
            onChange={(e) => setNewRow({ ...newRow, product: e.target.value })}
            placeholder="Товар"
            className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
          />

          <input
            type="text"
            value={newRow.category || ""}
            onChange={(e) => setNewRow({ ...newRow, category: e.target.value })}
            placeholder="Категорія"
            className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
          />

          <input
            type="number"
            value={newRow.sales ?? ""}
            onChange={(e) => setNewRow({ ...newRow, sales: parseInt(e.target.value) })}
            placeholder="Продажі"
            className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
          />

          <input
            type="number"
            value={newRow.price ?? ""}
            onChange={(e) => setNewRow({ ...newRow, price: parseInt(e.target.value) })}
            placeholder="Ціна"
            className="bg-slate-800 border border-slate-700 rounded-lg px-4 py-2 text-slate-100"
          />
        </div>

        <button
          onClick={handleAddRow}
          className="mt-4 flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 rounded-lg transition-colors"
        >
          <Plus className="w-4 h-4" />
          Додати запис
        </button>
      </div>

      {/* Data Preview */}
      <div className="bg-slate-900 border border-slate-800 rounded-lg p-6">
        <div className="flex items-center justify-between mb-4 flex-wrap gap-2">
          <h3 className="text-xl font-semibold">
            Попередній перегляд ({filteredData.length} з {data.length} записів)
          </h3>
          <div className="flex items-center gap-2">
            {hasActiveFilters && (
              <button
                onClick={clearFilters}
                className="flex items-center gap-2 px-3 py-2 bg-slate-800 hover:bg-slate-700 rounded-lg transition-colors text-sm"
              >
                <X className="w-4 h-4" />
                Очистити фільтри
              </button>
            )}
            <button
              onClick={handleExport}
              className="flex items-center gap-2 px-4 py-2 bg-slate-800 hover:bg-slate-700 rounded-lg transition-colors"
            >
              <FileText className="w-4 h-4" />
              Експорт CSV
            </button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-slate-800">
                <th className="text-left py-3 px-4 text-slate-400 font-medium">Дата</th>
                <th className="text-left py-3 px-4 text-slate-400 font-medium">Товар</th>
                <th className="text-left py-3 px-4 text-slate-400 font-medium">Категорія</th>
                <th className="text-right py-3 px-4 text-slate-400 font-medium">Продажі</th>
                <th className="text-right py-3 px-4 text-slate-400 font-medium">Ціна</th>
                <th className="text-center py-3 px-4 text-slate-400 font-medium">Дії</th>
              </tr>
              {/* Per-column filters */}
              <tr className="border-b border-slate-800 bg-slate-800/30">
                <th className="py-2 px-4">
                  <input
                    type="text"
                    value={filters.date}
                    onChange={(e) => updateFilter("date", e.target.value)}
                    placeholder="Пошук..."
                    className={filterInputClass}
                  />
                </th>
                <th className="py-2 px-4">
                  <input
                    type="text"
                    value={filters.product}
                    onChange={(e) => updateFilter("product", e.target.value)}
                    placeholder="Пошук..."
                    className={filterInputClass}
                  />
                </th>
                <th className="py-2 px-4">
                  <select
                    value={filters.category}
                    onChange={(e) => updateFilter("category", e.target.value)}
                    className={filterInputClass}
                  >
                    <option value="">Усі</option>
                    {categoryOptions.map(category => (
                      <option key={category} value={category}>{category}</option>
                    ))}
                  </select>
                </th>
                <th className="py-2 px-4">
                  <div className="flex gap-1">
                    <input
                      type="number"
                      value={filters.salesMin}
                      onChange={(e) => updateFilter("salesMin", e.target.value)}
                      placeholder="від"
                      className={filterInputClass}
                    />
                    <input
                      type="number"
                      value={filters.salesMax}
                      onChange={(e) => updateFilter("salesMax", e.target.value)}
                      placeholder="до"
                      className={filterInputClass}
                    />
                  </div>
                </th>
                <th className="py-2 px-4">
                  <div className="flex gap-1">
                    <input
                      type="number"
                      value={filters.priceMin}
                      onChange={(e) => updateFilter("priceMin", e.target.value)}
                      placeholder="від"
                      className={filterInputClass}
                    />
                    <input
                      type="number"
                      value={filters.priceMax}
                      onChange={(e) => updateFilter("priceMax", e.target.value)}
                      placeholder="до"
                      className={filterInputClass}
                    />
                  </div>
                </th>
                <th className="py-2 px-4"></th>
              </tr>
            </thead>
            <tbody>
              {paginatedData.map((row) => (
                <tr key={row.id} className="border-b border-slate-800 hover:bg-slate-800/50">
                  <td className="py-3 px-4">{row.date}</td>
                  <td className="py-3 px-4">{row.product}</td>
                  <td className="py-3 px-4">{row.category}</td>
                  <td className="text-right py-3 px-4">{row.sales}</td>
                  <td className="text-right py-3 px-4">₴{row.price.toLocaleString()}</td>
                  <td className="text-center py-3 px-4">
                    <button
                      onClick={() => handleDeleteRow(row.id)}
                      className="text-red-500 hover:text-red-400 p-1"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {data.length === 0 && (
          <div className="text-center py-12 text-slate-400">
            <FileText className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>Немає даних. Завантажте CSV або додайте записи вручну.</p>
          </div>
        )}

        {data.length > 0 && filteredData.length === 0 && (
          <div className="text-center py-12 text-slate-400">
            <FileText className="w-12 h-12 mx-auto mb-4 opacity-50" />
            <p>Немає записів, що відповідають фільтрам.</p>
          </div>
        )}

        {/* Pagination controls */}
        {filteredData.length > 0 && (
          <div className="flex items-center justify-between mt-4 flex-wrap gap-3">
            <div className="flex items-center gap-2 text-sm text-slate-400">
              <span>Рядків на сторінці:</span>
              <select
                value={pageSize}
                onChange={(e) => setPageSize(Number(e.target.value))}
                className="bg-slate-800 border border-slate-700 rounded px-2 py-1 text-sm text-slate-100"
              >
                {PAGE_SIZE_OPTIONS.map(size => (
                  <option key={size} value={size}>{size}</option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-3">
              <span className="text-sm text-slate-400">
                {(currentPage - 1) * pageSize + 1}
                –
                {Math.min(currentPage * pageSize, filteredData.length)}
                {" "}з{" "}
                {filteredData.length}
              </span>

              <div className="flex items-center gap-1">
                <button
                  onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                  disabled={currentPage === 1}
                  className="p-1.5 bg-slate-800 hover:bg-slate-700 rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                  aria-label="Попередня сторінка"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <span className="text-sm text-slate-300 px-2">
                  {currentPage} / {totalPages}
                </span>
                <button
                  onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                  disabled={currentPage === totalPages}
                  className="p-1.5 bg-slate-800 hover:bg-slate-700 rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
                  aria-label="Наступна сторінка"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Validation Info */}
      <div className="bg-blue-500/10 border border-blue-500/20 rounded-lg p-6">
        <h4 className="font-semibold mb-2 flex items-center gap-2">
          <CheckCircle className="w-5 h-5 text-blue-500" />
          Вимоги до формату даних
        </h4>
        <ul className="space-y-1 text-sm text-slate-300">
          <li>• CSV файл з заголовками: Date, Product, Category, Sales, Price</li>
          <li>• Формат дати: YYYY-MM-DD (наприклад, 2026-05-05)</li>
          <li>• Продажі та ціна мають бути числовими значеннями</li>
          <li>• Всі поля обов'язкові для заповнення</li>
        </ul>
      </div>
    </div>
  );
}