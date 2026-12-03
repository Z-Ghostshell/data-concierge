import { NavLink, Outlet } from "react-router-dom";

export const OPS_SECTIONS = [
  { id: "cleanup", label: "Cleanup", path: "cleanup" },
] as const;

export default function OpsLayout() {
  return (
    <div>
      <h1 className="text-xl font-semibold text-slate-900 mb-4">Ops</h1>

      <div className="flex gap-1 mb-6 border-b border-slate-200">
        {OPS_SECTIONS.map((section) => (
          <NavLink
            key={section.id}
            to={`/ops/${section.path}`}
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
