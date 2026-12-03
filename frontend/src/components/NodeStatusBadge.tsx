import {
  AlertCircle,
  CheckCircle,
  Circle,
  Loader,
  MinusCircle,
  SkipForward,
} from "lucide-react";

const STATUS_CONFIG: Record<
  string,
  { icon: typeof Circle; color: string; bg: string }
> = {
  pending: { icon: Circle, color: "text-slate-500", bg: "bg-slate-100" },
  running: { icon: Loader, color: "text-blue-600", bg: "bg-blue-100" },
  success: { icon: CheckCircle, color: "text-green-600", bg: "bg-green-100" },
  failed: { icon: AlertCircle, color: "text-red-600", bg: "bg-red-100" },
  cancelled: {
    icon: MinusCircle,
    color: "text-orange-600",
    bg: "bg-orange-100",
  },
  skipped: { icon: SkipForward, color: "text-slate-400", bg: "bg-slate-50" },
};

export default function NodeStatusBadge({
  status,
  size = "sm",
}: {
  status: string;
  size?: "sm" | "lg";
}) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.pending;
  const Icon = config.icon;
  const iconSize = size === "lg" ? "w-5 h-5" : "w-3.5 h-3.5";
  const textSize = size === "lg" ? "text-sm" : "text-xs";
  const padding = size === "lg" ? "px-2.5 py-1" : "px-1.5 py-0.5";

  return (
    <span
      className={`inline-flex items-center gap-1 ${padding} rounded-full ${config.bg} ${config.color} ${textSize} font-medium`}
    >
      <Icon
        className={`${iconSize} ${status === "running" ? "animate-spin" : ""}`}
      />
      {status}
    </span>
  );
}
