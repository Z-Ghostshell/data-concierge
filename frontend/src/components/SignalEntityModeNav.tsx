import { BarChart3, Radio } from "lucide-react";
import { Link } from "react-router-dom";

export type SignalEntityMode = "viewer" | "features";

interface SignalEntityModeNavProps {
  slug: string;
  mode: SignalEntityMode;
}

const tabClass = (active: boolean) =>
  `inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
    active
      ? "bg-white text-concierge-700 shadow-sm"
      : "text-slate-600 hover:text-slate-900"
  }`;

export default function SignalEntityModeNav({
  slug,
  mode,
}: SignalEntityModeNavProps) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <h1 className="text-2xl font-semibold text-slate-900 font-mono">
        {slug}
      </h1>
      <span className="text-slate-300 select-none" aria-hidden>
        |
      </span>
      <nav
        className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5"
        aria-label="Signal entity views"
      >
        <Link
          to={`/signals/${slug}`}
          className={tabClass(mode === "viewer")}
          aria-current={mode === "viewer" ? "page" : undefined}
        >
          <Radio className="h-4 w-4" />
          Viewer
        </Link>
        <Link
          to={`/features/${slug}`}
          className={tabClass(mode === "features")}
          aria-current={mode === "features" ? "page" : undefined}
        >
          <BarChart3 className="h-4 w-4" />
          Features
        </Link>
      </nav>
    </div>
  );
}
