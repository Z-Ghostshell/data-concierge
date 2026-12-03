const STORAGE_KEY = "dc-pipeline-list-filters";

export type EnabledFilter = "enabled" | "disabled" | "all";

export const ENABLED_FILTER_DEFAULT: EnabledFilter = "enabled";

export interface PipelineListFilters {
  group: string | null;
  enabled: EnabledFilter;
}

export function parseEnabledFilter(param: string | null): EnabledFilter {
  if (param === "disabled") return "disabled";
  if (param === "all") return "all";
  return ENABLED_FILTER_DEFAULT;
}

export function buildListSearchParams(
  group: string | null,
  enabledFilter: EnabledFilter,
): Record<string, string> {
  const params: Record<string, string> = {};
  if (group) params.group = group;
  if (enabledFilter !== ENABLED_FILTER_DEFAULT) {
    params.enabled = enabledFilter;
  }
  return params;
}

export function filtersFromSearchParams(
  searchParams: URLSearchParams,
): PipelineListFilters {
  const group = searchParams.get("group");
  return {
    group: group != null && group !== "" ? group : null,
    enabled: parseEnabledFilter(searchParams.get("enabled")),
  };
}

export function hasFilterSearchParams(searchParams: URLSearchParams): boolean {
  return searchParams.has("group") || searchParams.has("enabled");
}

export function loadPipelineListFilters(): PipelineListFilters | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PipelineListFilters>;
    const enabled = parseEnabledFilter(
      typeof parsed.enabled === "string" ? parsed.enabled : null,
    );
    const group = typeof parsed.group === "string" ? parsed.group : null;
    return { group, enabled };
  } catch {
    return null;
  }
}

export function savePipelineListFilters(filters: PipelineListFilters): void {
  try {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(filters));
  } catch {
    // ignore quota errors
  }
}

export function pipelineListHref(
  overrides?: Partial<PipelineListFilters>,
): string {
  const stored = loadPipelineListFilters();
  const group =
    overrides?.group !== undefined ? overrides.group : (stored?.group ?? null);
  const enabled =
    overrides?.enabled !== undefined
      ? overrides.enabled
      : (stored?.enabled ?? ENABLED_FILTER_DEFAULT);
  const qs = new URLSearchParams(
    buildListSearchParams(group, enabled),
  ).toString();
  return `/pipelines${qs ? `?${qs}` : ""}`;
}
