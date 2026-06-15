import { createBrowserRouter } from "react-router";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { Forecasting } from "./pages/Forecasting";
import { Analytics } from "./pages/Analytics";
import { DataInput } from "./pages/DataInput";
import { DecisionSupport } from "./pages/DecisionSupport";
import { NotFound } from "./pages/NotFound";

export const router = createBrowserRouter([
  {
    path: "/",
    Component: Layout,
    children: [
      { index: true, Component: Dashboard },
      { path: "forecasting", Component: Forecasting },
      { path: "analytics", Component: Analytics },
      { path: "data-input", Component: DataInput },
      { path: "decision-support", Component: DecisionSupport },
      { path: "*", Component: NotFound },
    ],
  },
]);
