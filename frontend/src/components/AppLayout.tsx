import {
  Activity,
  BarChart3,
  BookOpen,
  Database,
  ExternalLink,
  GitBranch,
  KeyRound,
  Layers,
  Radio,
  Wrench,
} from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAdminKeyReady } from "../hooks/useAdminKeyReady";
import AdminKeyProvider from "./AdminKeyProvider";
import { ensureAdminKey, changeAdminKey } from "../lib/adminKey";
import { pipelineListHref } from "../lib/pipelineListFilters";
import { getModelLoungeUrl } from "../lib/siblingAppUrls";

function NavAdminKey() {
  const ready = useAdminKeyReady();
  if (!ready) {
    return (
      <button
        type="button"
        onClick={() => ensureAdminKey()}
        className="text-xs text-amber-700 bg-amber-50 border border-amber-200 px-2 py-1 rounded hover:bg-amber-100"
      >
        Set admin key
      </button>
    );
  }
  return (
    <button
      type="button"
      onClick={() => changeAdminKey()}
      className="text-xs text-slate-500 hover:text-concierge-600 flex items-center gap-1"
      title="Change admin API key"
    >
      <KeyRound className="w-3.5 h-3.5" />
      Change key
    </button>
  );
}

function AppLayoutInner() {
  return (
    <div className="min-h-screen bg-slate-50">
      <nav className="bg-white border-b border-slate-200 px-6 py-3">
        <div className="max-w-7xl mx-auto flex items-center gap-6">
          <div className="flex items-center gap-2">
            <Link
              to={pipelineListHref()}
              className="flex items-center gap-2 text-concierge-700 font-semibold text-lg"
            >
              <Database className="w-5 h-5" />
              Data Concierge
            </Link>
            {getModelLoungeUrl() ? (
              <a
                href={getModelLoungeUrl() ?? undefined}
                target="_blank"
                rel="noopener noreferrer"
                title="Open Model Lounge"
                className="flex items-center gap-1 text-xs text-slate-500 hover:text-violet-700 border border-slate-200 rounded-md px-2 py-1"
              >
                Model Lounge
                <ExternalLink className="w-3 h-3 opacity-60" />
              </a>
            ) : null}
          </div>
          <div className="flex items-center gap-4 text-sm text-slate-600">
            <NavLink
              to={pipelineListHref()}
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <GitBranch className="w-4 h-4" />
              Pipelines
            </NavLink>
            <NavLink
              to="/runs"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <Activity className="w-4 h-4" />
              Runs
            </NavLink>
            <NavLink
              to="/node-envs"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <Layers className="w-4 h-4" />
              Env
            </NavLink>
            <NavLink
              to="/signals"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <Radio className="w-4 h-4" />
              Signals
            </NavLink>
            <NavLink
              to="/features"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <BarChart3 className="w-4 h-4" />
              Features
            </NavLink>
            <NavLink
              to="/ops"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <Wrench className="w-4 h-4" />
              Ops
            </NavLink>
            <NavLink
              to="/docs"
              className={({ isActive }) =>
                `flex items-center gap-1 hover:text-concierge-600 ${isActive ? "text-concierge-700 font-medium" : ""}`
              }
            >
              <BookOpen className="w-4 h-4" />
              Docs
            </NavLink>
          </div>
          <div className="ml-auto">
            <NavAdminKey />
          </div>
        </div>
      </nav>
      <main className="max-w-7xl mx-auto px-6 py-6">
        <Outlet />
      </main>
    </div>
  );
}

export default function AppLayout() {
  return (
    <AdminKeyProvider>
      <AppLayoutInner />
    </AdminKeyProvider>
  );
}
