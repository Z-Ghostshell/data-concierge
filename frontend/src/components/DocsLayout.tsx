import { NavLink, Outlet } from "react-router-dom";

export const DOCS_SECTIONS = [
  { id: "nodes", label: "Nodes", path: "nodes" },
] as const;

export default function DocsLayout() {
  return (
    <div>
      <h1 className="text-xl font-semibold text-slate-900 mb-4">
        Documentation
      </h1>

      <div className="flex gap-1 mb-6 border-b border-slate-200">
        {DOCS_SECTIONS.map((section) => (
          <NavLink
            key={section.id}
            to={`/docs/${section.path}`}
            className={({ isActive }) =>
              `px-4 py-2 text-sm font-medium border-b-2 -mb-px ${
                isActive
                  ? "border-concierge-600 text-concierge-700"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`
            }
          >
            {section.label}
          </NavLink>
        ))}
      </div>

      <Outlet />
    </div>
  );
}
