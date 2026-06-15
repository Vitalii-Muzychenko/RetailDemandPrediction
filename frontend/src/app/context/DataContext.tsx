import React, { createContext, useState, useEffect } from "react";

export interface DataRow {
  id: string;
  date: string;
  product: string;
  category: string;
  sales: number;
  price: number;
}

interface DataContextValue {
  rows: DataRow[];
  setRows: (rows: DataRow[]) => void;
}

export const DataContext = createContext<DataContextValue>({ rows: [], setRows: () => {} });

export const DataProvider: React.FC<React.PropsWithChildren<{}>> = ({ children }) => {
  const [rows, setRows] = useState<DataRow[]>([]);

  useEffect(() => {
    const load = async () => {
      try {
        const res = await fetch(`/api/data/rows`);
        if (!res.ok) return;
        const data: DataRow[] = await res.json();
        setRows(data);
      } catch (e) {
        // ignore; UI components will handle empty state
      }
    };
    load();
  }, []);

  return (
    <DataContext.Provider value={{ rows, setRows }}>{children}</DataContext.Provider>
  );
};

export default DataContext;
