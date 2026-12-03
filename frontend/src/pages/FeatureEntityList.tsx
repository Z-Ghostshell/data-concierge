import { BarChart3, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, SignalEntity } from "../api/client";

export default function FeatureEntityList() {
  const [entities, setEntities] = useState<SignalEntity[]>([]);
  const [planSlugs, setPlanSlugs] = useState<Set<string>>(new Set());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    api.signals
      .listEntities()
      .then(async (list) => {
        setEntities(list);
        const withPlan = new Set<string>();
        await Promise.all(
          list.map(async (e) => {
            try {
              await api.signals.getLatestFeaturePlan(e.slug);
              withPlan.add(e.slug);
            } catch {
              /* no plan yet */
            }
          }),
        );
        setPlanSlugs(withPlan);
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading features...
      </div>
    );
  }

  if (error) {
    return (
      <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
        {error}
      </div>
    );
  }

  return (
    <div>
      <div className="flex items-center gap-2 mb-6">
        <BarChart3 className="w-6 h-6 text-concierge-600" />
        <h1 className="text-2xl font-semibold text-slate-900">Features</h1>
      </div>
      <p className="text-sm text-slate-600 mb-6">
        Feature extraction plans and statistics mined from signal entity JSON
        payloads.
      </p>

      <div className="bg-white rounded-lg border border-slate-200 overflow-hidden">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-600">
            <tr>
              <th className="text-left px-4 py-3 font-medium">Signal entity</th>
              <th className="text-left px-4 py-3 font-medium">Plan</th>
              <th className="text-left px-4 py-3 font-medium" />
            </tr>
          </thead>
          <tbody>
            {entities.length === 0 ? (
              <tr>
                <td
                  colSpan={3}
                  className="px-4 py-8 text-center text-slate-500"
                >
                  No signal entities. Create one under Signals first.
                </td>
              </tr>
            ) : (
              entities.map((e) => (
                <tr
                  key={e.slug}
                  className="border-t border-slate-100 hover:bg-slate-50"
                >
                  <td className="px-4 py-3">
                    <Link
                      to={`/features/${e.slug}`}
                      className="font-medium text-concierge-700 hover:underline"
                    >
                      {e.slug}
                    </Link>
                    <p className="text-xs text-slate-500">{e.display_name}</p>
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {planSlugs.has(e.slug) ? (
                      <span className="text-xs bg-green-50 text-green-800 px-2 py-0.5 rounded">
                        plan exists
                      </span>
                    ) : (
                      <span className="text-xs text-slate-400">no plan</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/features/${e.slug}`}
                      className="text-concierge-600 hover:underline inline-flex items-center gap-1"
                    >
                      Open
                      <ChevronRight className="w-4 h-4" />
                    </Link>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
