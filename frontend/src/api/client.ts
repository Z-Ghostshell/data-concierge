import { adminKeyHeaders, clearAdminKey, parseApiError } from "../lib/adminKey";

export {
  changeAdminKey,
  clearAdminKey,
  ensureAdminKey,
  getAdminKey,
  hasAdminKey,
  setAdminKey,
} from "../lib/adminKey";

const BASE = "/api/v1";

async function request<T>(path: string, opts?: RequestInit): Promise<T> {
  const { headers: extraHeaders, ...rest } = opts ?? {};
  const mergedHeaders: Record<string, string> = {
    "Content-Type": "application/json",
    ...(extraHeaders as Record<string, string> | undefined),
  };
  const resp = await fetch(`${BASE}${path}`, {
    ...rest,
    headers: mergedHeaders,
  });
  if (!resp.ok) {
    const body = await resp.text();
    if (resp.status === 401 && mergedHeaders["X-Data-Concierge-Admin-Key"]) {
      clearAdminKey();
    }
    throw new Error(parseApiError(`${resp.status}: ${body}`));
  }
  if (resp.status === 204) return undefined as T;
  return resp.json();
}

export const PIPELINE_GROUP_UNGROUPED = "__ungrouped__";

export interface Pipeline {
  id: string;
  name: string;
  description: string | null;
  schedule_cron: string | null;
  enabled: boolean;
  groups: string[];
  node_count: number;
  edge_count: number;
  created_at: string;
  updated_at: string;
}

export interface PipelineNodeDef {
  id: string;
  type: string;
  params: Record<string, unknown>;
  materialize: boolean;
  node_env?: string | null;
}

export interface PipelineDetail extends Pipeline {
  definition: {
    name: string;
    default_node_env?: string | null;
    nodes: PipelineNodeDef[];
    edges: {
      from: string;
      to: string;
      output_key?: string;
      input_key?: string;
    }[];
  };
  context_schema: Record<string, unknown> | null;
}

export interface PipelineYamlFile {
  path: string;
  content: string;
}

export type PipelineLoadPreviewAction = "create" | "update" | "skip" | "error";

export interface PipelineLoadPreviewFile {
  path: string;
  pipeline_names: string[];
  action: PipelineLoadPreviewAction;
  errors: string[];
}

export interface PipelineLoadPreviewResponse {
  files: PipelineLoadPreviewFile[];
}

export interface PipelineLoadFileResult {
  path: string;
  result: "created" | "updated" | "skipped" | "failed";
  pipeline_names: string[];
  errors: string[];
}

export interface PipelineLoadResponse {
  created: number;
  updated: number;
  skipped: number;
  failed: number;
  files: PipelineLoadFileResult[];
}

export interface ProgressView {
  message: string;
  processed: number | null;
  total: number | null;
  node_id: string | null;
  phase: string | null;
  updated_at: number | null;
}

export interface NodeExecution {
  id: string;
  node_id: string;
  node_type: string;
  status: string;
  error_message: string | null;
  artifact_path: string | null;
  duration_ms: number | null;
  started_at: string | null;
  finished_at: string | null;
  progress?: ProgressView | null;
}

export interface Run {
  id: string;
  pipeline_id: string;
  pipeline_name: string | null;
  status: string;
  context: Record<string, unknown> | null;
  node_env?: string | null;
  target_node_id: string | null;
  started_at: string | null;
  finished_at: string | null;
  created_at: string;
}

export interface RunDetail extends Run {
  node_executions: NodeExecution[];
  progress?: ProgressView | null;
}

export interface RunLogLine {
  seq: number;
  ts: string;
  level: string;
  logger: string;
  node_id: string | null;
  message: string;
}

export interface RunLogsResponse {
  lines: RunLogLine[];
  next_after_seq: number;
  has_more: boolean;
}

export interface RunEnvironmentVariable {
  key: string;
  configured: boolean;
  is_secret: boolean;
  value: string | null;
  value_masked: string | null;
  source: string | null;
}

export interface RunNodeEnvironment {
  node_id: string;
  node_type: string;
  execution_status: string;
  profile_name: string | null;
  profile_exists: boolean;
  variables: RunEnvironmentVariable[];
  llm_router_ready: boolean;
  warnings: string[];
}

export interface RunEnvironmentResponse {
  pipeline_id: string;
  pipeline_name: string | null;
  default_node_env: string | null;
  run_node_env: string | null;
  nodes: RunNodeEnvironment[];
}

export interface ArtifactFileEntry {
  path: string;
  name: string;
  size_bytes: number;
  previewable: boolean;
  root: string;
}

export interface ArtifactListResponse {
  run_id: string;
  files: ArtifactFileEntry[];
}

export interface ArtifactContentResponse {
  path: string;
  content: string;
  media_type: string;
  truncated: boolean;
  size_bytes: number;
}

export interface NodeType {
  type: string;
  class: string;
  module: string;
  doc: string;
}

export interface SignalBackend {
  id: string;
  kind: string;
  display_name: string;
  config: Record<string, unknown> | null;
  created_at: string;
}

export interface SignalEntity {
  id: string;
  slug: string;
  display_name: string;
  entity_type: string;
  backend_id: string;
  table_name: string;
  key_hint: string | null;
  viewer_inspector_id: string | null;
  active_read_version: string;
  active_write_version: string;
  next_version: string;
  available_versions: string[];
  created_at: string;
  row_count: number;
}

export interface SignalEntityVersion {
  version: string;
  row_count: number;
  created_at: string;
  is_active_read: boolean;
  is_active_write: boolean;
  annotation?: string | null;
}

export interface SignalVersionReplicateResult {
  rows_copied: number;
}

export interface SignalViewerDefinition {
  id: string;
  label: string;
  description?: string | null;
  match?: Record<string, unknown> | null;
}

export interface SignalViewerConfig {
  inspector_id: string;
  available_inspectors: SignalViewerDefinition[];
}

export interface FeatureAnalyzerDefinition {
  id: string;
  label: string;
  description?: string | null;
}

export interface GeoAnalyzerConfig {
  latitude_path: string;
  longitude_path: string;
  label_path?: string | null;
  latitude_feature?: string | null;
  longitude_feature?: string | null;
  label_feature?: string | null;
}

export interface GeoAnalyzerPoint {
  signal_key: string;
  lat: number;
  lng: number;
  label?: string | null;
}

export interface GeoAnalyzerPointsResponse {
  points: GeoAnalyzerPoint[];
  total_rows: number;
  mapped: number;
  skipped: number;
  config: GeoAnalyzerConfig;
}

export interface TimeSeriesAnalyzerConfig {
  timestamp_path: string;
  value_path: string;
  timestamp_feature?: string | null;
  value_feature?: string | null;
}

export interface TimeSeriesAnalyzerPoint {
  signal_key: string;
  timestamp: string;
  timestamp_ms: number;
  value: number;
}

export interface TimeSeriesAnalyzerPointsResponse {
  points: TimeSeriesAnalyzerPoint[];
  total_rows: number;
  mapped: number;
  skipped: number;
  config: TimeSeriesAnalyzerConfig;
}

export interface SignalRow {
  signal_key: string;
  payload: Record<string, unknown>;
  updated_at: string;
  source_run_id: string | null;
}

export interface SignalRowList {
  items: SignalRow[];
  total: number;
  limit: number;
  offset: number;
}

export interface SignalRowDeleteResult {
  deleted: number;
  not_found: string[];
}

export interface FeaturePlan {
  id: string;
  signal_entity_id: string;
  signal_slug: string;
  version: number;
  dsl: Record<string, unknown>;
  analyzer_type: string;
  created_by_run_id: string | null;
  created_at: string;
}

export interface FeatureStackSnapshot {
  id: string;
  signal_entity_id: string;
  signal_slug: string;
  plan_id: string;
  plan_version: number;
  run_id: string | null;
  sample_size: number;
  key_prefix: string | null;
  statistics: Record<string, unknown>;
  created_at: string;
}

export interface FeatureAnalyzeResult {
  run_id: string;
  pipeline_id: string;
  pipeline_name: string;
}

export interface FeatureStackExecuteResult {
  signal_slug: string;
  sample_size: number;
  key_prefix: string | null;
  plan_version: number | null;
  plan_dsl: Record<string, unknown>;
  statistics: Record<string, unknown>;
  snapshot_id: string | null;
}

export type SignalMigrationPiece = "catalog" | "rows" | "plans";
export type MigrationConflictMode = "upsert" | "skip_existing";
export type MigrationDirection =
  "to_dev" | "from_dev" | "to_prod" | "from_prod";
export type MigrationDeploymentRole = "local" | "dev" | "prod";

export interface MigrationConfig {
  enabled: boolean;
  deployment_role: MigrationDeploymentRole;
  allowed_directions: MigrationDirection[];
  dev_base_url: string;
  prod_base_url: string;
  row_batch_size: number;
}

export interface SignalMigrationRequestBody {
  slug: string;
  pieces: SignalMigrationPiece[];
  key_prefix?: string | null;
  row_version?: string | null;
  conflict_mode: MigrationConflictMode;
  direction?: MigrationDirection;
  dev_admin_key: string;
  dev_base_url?: string | null;
  wipe_target?: boolean;
}

export interface SignalMigrationDevEntityInfo {
  slug: string;
  display_name: string;
  active_read_version: string;
  available_versions: string[];
}

export interface CatalogMigrationCounts {
  action: "create" | "update" | "skip" | "none";
}

export interface RowsMigrationCounts {
  local_total: number;
  would_create: number;
  would_update: number;
  would_skip: number;
}

export interface PlansMigrationCounts {
  local_total: number;
  would_append: number;
  would_skip: number;
}

export interface WipeTargetCounts {
  rows: number;
  plans: number;
  catalog: boolean;
}

export interface SignalMigrationDryRunResult {
  slug: string;
  dev_base_url: string;
  direction?: MigrationDirection;
  catalog?: CatalogMigrationCounts | null;
  rows?: RowsMigrationCounts | null;
  plans?: PlansMigrationCounts | null;
  wipe?: WipeTargetCounts | null;
}

export interface SignalMigrationExecuteResult {
  slug: string;
  dev_base_url: string;
  direction?: MigrationDirection;
  catalog_applied: "create" | "update" | "skip" | "none";
  rows_created: number;
  rows_updated: number;
  rows_skipped: number;
  plans_appended: number;
  wipe?: WipeTargetCounts | null;
}

export type ArtifactTier = "signal" | "failed" | "bronze_only" | "orphan";

export interface ArtifactPathUsage {
  name: string;
  bytes: number;
}

export interface ArtifactSummary {
  artifact_root: string;
  storage: string;
  total_bytes: number | null;
  used_bytes: number | null;
  free_bytes: number | null;
  top_level: ArtifactPathUsage[];
  defaults: Record<string, number | boolean>;
}

export interface ArtifactPurgeRequestBody {
  tiers: ArtifactTier[];
  signal_retention_days?: number | null;
  failed_retention_days?: number | null;
  bronze_only_retention_days?: number | null;
  orphan_days?: number | null;
  limit?: number;
  confirm?: boolean;
}

export interface ArtifactPurgeItem {
  run_id: string | null;
  pipeline_name: string | null;
  tier: ArtifactTier | null;
  bytes: number;
  paths: string[];
  action: string;
  skipped_reason: string | null;
}

export interface ArtifactPurgeReport {
  dry_run: boolean;
  runs_eligible: number;
  runs_deleted: number;
  orphans_deleted: number;
  bytes_freed: number;
  items: ArtifactPurgeItem[];
  errors: string[];
}

export const api = {
  pipelines: {
    list: (group?: string, enabled?: boolean) => {
      const params = new URLSearchParams();
      if (group != null && group !== "") {
        params.set("group", group);
      }
      if (enabled !== undefined) {
        params.set("enabled", enabled ? "true" : "false");
      }
      const qs = params.toString();
      return request<Pipeline[]>(`/pipelines${qs ? `?${qs}` : ""}`);
    },
    listGroups: () => request<string[]>("/pipelines/groups"),
    get: (id: string) => request<PipelineDetail>(`/pipelines/${id}`),
    create: (definition: Record<string, unknown>) =>
      request<PipelineDetail>("/pipelines", {
        method: "POST",
        body: JSON.stringify({ definition }),
      }),
    update: (
      id: string,
      data: {
        enabled?: boolean;
        definition?: Record<string, unknown>;
        groups?: string[];
        schedule_cron?: string | null;
      },
    ) =>
      request<PipelineDetail>(`/pipelines/${id}`, {
        method: "PATCH",
        body: JSON.stringify(data),
      }),
    delete: (id: string) =>
      request<void>(`/pipelines/${id}`, { method: "DELETE" }),
    loadPreview: (files: PipelineYamlFile[], update: boolean) =>
      request<PipelineLoadPreviewResponse>("/pipelines/load/preview", {
        method: "POST",
        body: JSON.stringify({ files, update }),
      }),
    load: (
      files: PipelineYamlFile[],
      selectedPaths: string[],
      update: boolean,
    ) =>
      request<PipelineLoadResponse>("/pipelines/load", {
        method: "POST",
        body: JSON.stringify({
          files,
          selected_paths: selectedPaths,
          update,
        }),
      }),
  },
  runs: {
    listForPipeline: (pipelineId: string) =>
      request<Run[]>(`/pipelines/${pipelineId}/runs`),
    listAll: () => request<Run[]>("/runs"),
    get: (id: string) => request<RunDetail>(`/runs/${id}`),
    getEnvironment: (id: string) =>
      request<RunEnvironmentResponse>(`/runs/${id}/environment`),
    trigger: (
      pipelineId: string,
      context: Record<string, unknown> = {},
      targetNodeId?: string,
      nodeEnv?: string,
    ) =>
      request<Run>(`/pipelines/${pipelineId}/runs`, {
        method: "POST",
        body: JSON.stringify({
          context,
          target_node_id: targetNodeId,
          node_env: nodeEnv || null,
        }),
      }),
    listArtifacts: (runId: string) =>
      request<ArtifactListResponse>(`/runs/${runId}/artifacts`),
    getArtifactContent: (runId: string, path: string) =>
      request<ArtifactContentResponse>(
        `/runs/${runId}/artifacts/content?path=${encodeURIComponent(path)}`,
      ),
    getLogs: (runId: string, afterSeq = 0, limit = 500) =>
      request<RunLogsResponse>(
        `/runs/${runId}/logs?after_seq=${afterSeq}&limit=${limit}`,
      ),
    getStep: (runId: string, nodeId: string) =>
      request<NodeExecution>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}`,
      ),
    getStepEnvironment: (runId: string, nodeId: string) =>
      request<RunNodeEnvironment>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/environment`,
      ),
    getStepLogs: (runId: string, nodeId: string, afterSeq = 0, limit = 500) =>
      request<RunLogsResponse>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/logs?after_seq=${afterSeq}&limit=${limit}`,
      ),
    listStepArtifacts: (runId: string, nodeId: string) =>
      request<ArtifactListResponse>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/artifacts`,
      ),
    getStepArtifactContent: (runId: string, nodeId: string, path: string) =>
      request<ArtifactContentResponse>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/artifacts/content?path=${encodeURIComponent(path)}`,
      ),
    cancel: (runId: string) =>
      request<RunDetail>(`/runs/${runId}/cancel`, { method: "POST" }),
    cancelStep: (runId: string, nodeId: string) =>
      request<RunDetail>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/cancel`,
        { method: "POST" },
      ),
    restartStep: (runId: string, nodeId: string) =>
      request<RunDetail>(
        `/runs/${runId}/steps/${encodeURIComponent(nodeId)}/restart`,
        { method: "POST" },
      ),
  },
  nodes: {
    listTypes: () => request<NodeType[]>("/nodes"),
  },
  nodeEnvs: {
    list: () => request<NodeEnvSummary[]>("/node-envs"),
    get: (id: string) => request<NodeEnvDetail>(`/node-envs/${id}`),
    create: (data: { name: string; description?: string }) =>
      request<NodeEnvDetail>("/node-envs", {
        method: "POST",
        headers: adminKeyHeaders(),
        body: JSON.stringify(data),
      }),
    update: (id: string, data: { name?: string; description?: string }) =>
      request<NodeEnvDetail>(`/node-envs/${id}`, {
        method: "PATCH",
        headers: adminKeyHeaders(),
        body: JSON.stringify(data),
      }),
    delete: (id: string) =>
      request<void>(`/node-envs/${id}`, {
        method: "DELETE",
        headers: adminKeyHeaders(),
      }),
    updateVariables: (id: string, updates: { key: string; value: string }[]) =>
      request<NodeEnvDetail>(`/node-envs/${id}/variables`, {
        method: "PUT",
        headers: adminKeyHeaders(),
        body: JSON.stringify({ updates }),
      }),
  },
  signals: {
    listBackends: () => request<SignalBackend[]>("/signals/backends"),
    listEntities: () => request<SignalEntity[]>("/signals/entities"),
    getEntity: (slug: string) =>
      request<SignalEntity>(`/signals/entities/${encodeURIComponent(slug)}`),
    listViewers: () => request<SignalViewerDefinition[]>("/signals/viewers"),
    listAnalyzers: () =>
      request<FeatureAnalyzerDefinition[]>("/signals/analyzers"),
    getGeoAnalyzerConfig: (slug: string) =>
      request<{ config: GeoAnalyzerConfig }>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/geo`,
      ),
    setGeoAnalyzerConfig: (slug: string, config: GeoAnalyzerConfig) =>
      request<{ config: GeoAnalyzerConfig }>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/geo`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ config }),
        },
      ),
    getGeoAnalyzerPoints: (
      slug: string,
      params?: { limit?: number; key_prefix?: string },
    ) => {
      const qs = new URLSearchParams();
      if (params?.limit != null) qs.set("limit", String(params.limit));
      if (params?.key_prefix) qs.set("key_prefix", params.key_prefix);
      const q = qs.toString();
      return request<GeoAnalyzerPointsResponse>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/geo/points${q ? `?${q}` : ""}`,
      );
    },
    getTimeSeriesAnalyzerConfig: (slug: string) =>
      request<{ config: TimeSeriesAnalyzerConfig }>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/time-series`,
      ),
    setTimeSeriesAnalyzerConfig: (
      slug: string,
      config: TimeSeriesAnalyzerConfig,
    ) =>
      request<{ config: TimeSeriesAnalyzerConfig }>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/time-series`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ config }),
        },
      ),
    getTimeSeriesAnalyzerPoints: (
      slug: string,
      params?: { limit?: number; key_prefix?: string },
    ) => {
      const qs = new URLSearchParams();
      if (params?.limit != null) qs.set("limit", String(params.limit));
      if (params?.key_prefix) qs.set("key_prefix", params.key_prefix);
      const q = qs.toString();
      return request<TimeSeriesAnalyzerPointsResponse>(
        `/signals/entities/${encodeURIComponent(slug)}/analyzers/time-series/points${q ? `?${q}` : ""}`,
      );
    },
    getViewerConfig: (slug: string) =>
      request<SignalViewerConfig>(
        `/signals/entities/${encodeURIComponent(slug)}/viewer`,
      ),
    setViewerConfig: (slug: string, body: { inspector_id: string }) =>
      request<SignalViewerConfig>(
        `/signals/entities/${encodeURIComponent(slug)}/viewer`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify(body),
        },
      ),
    createEntity: (data: {
      slug: string;
      display_name: string;
      entity_type?: string;
      backend_id?: string;
      key_hint?: string;
    }) =>
      request<SignalEntity>("/signals/entities", {
        method: "POST",
        headers: adminKeyHeaders(),
        body: JSON.stringify(data),
      }),
    deleteEntity: (slug: string) =>
      request<void>(`/signals/entities/${encodeURIComponent(slug)}`, {
        method: "DELETE",
        headers: adminKeyHeaders(),
      }),
    listRows: (
      slug: string,
      params?: {
        limit?: number;
        offset?: number;
        key_prefix?: string;
        version?: string;
      },
    ) => {
      const qs = new URLSearchParams();
      if (params?.limit != null) qs.set("limit", String(params.limit));
      if (params?.offset != null) qs.set("offset", String(params.offset));
      if (params?.key_prefix) qs.set("key_prefix", params.key_prefix);
      if (params?.version) qs.set("version", params.version);
      const q = qs.toString();
      return request<SignalRowList>(
        `/signals/entities/${encodeURIComponent(slug)}/rows${q ? `?${q}` : ""}`,
      );
    },
    searchRows: (
      slug: string,
      params: {
        q: string;
        scope?: "fields" | "json";
        fields?: string;
        limit?: number;
        offset?: number;
        version?: string;
      },
    ) => {
      const qs = new URLSearchParams();
      qs.set("q", params.q);
      if (params.scope) qs.set("scope", params.scope);
      if (params.fields) qs.set("fields", params.fields);
      if (params.limit != null) qs.set("limit", String(params.limit));
      if (params.offset != null) qs.set("offset", String(params.offset));
      if (params.version) qs.set("version", params.version);
      return request<SignalRowList>(
        `/signals/entities/${encodeURIComponent(slug)}/search?${qs.toString()}`,
      );
    },
    getRow: (slug: string, signalKey: string, version?: string) => {
      const qs = new URLSearchParams();
      if (version) qs.set("version", version);
      const q = qs.toString();
      return request<SignalRow>(
        `/signals/entities/${encodeURIComponent(slug)}/rows/${encodeURIComponent(signalKey)}${q ? `?${q}` : ""}`,
      );
    },
    updateRow: (
      slug: string,
      signalKey: string,
      payload: Record<string, unknown>,
      version?: string,
    ) =>
      request<SignalRow>(
        `/signals/entities/${encodeURIComponent(slug)}/rows/${encodeURIComponent(signalKey)}`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ payload, version }),
        },
      ),
    createRow: (
      slug: string,
      signalKey: string,
      payload: Record<string, unknown>,
      version?: string,
    ) =>
      request<SignalRow>(`/signals/entities/${encodeURIComponent(slug)}/rows`, {
        method: "POST",
        headers: adminKeyHeaders(),
        body: JSON.stringify({ signal_key: signalKey, payload, version }),
      }),
    listVersions: (slug: string) =>
      request<SignalEntityVersion[]>(
        `/signals/entities/${encodeURIComponent(slug)}/versions`,
      ),
    createVersion: (slug: string) =>
      request<SignalEntityVersion>(
        `/signals/entities/${encodeURIComponent(slug)}/versions`,
        {
          method: "POST",
          headers: adminKeyHeaders(),
        },
      ),
    deleteVersion: (slug: string, version: string) =>
      request<void>(
        `/signals/entities/${encodeURIComponent(slug)}/versions/${encodeURIComponent(version)}`,
        {
          method: "DELETE",
          headers: adminKeyHeaders(),
        },
      ),
    setVersionAnnotation: (
      slug: string,
      version: string,
      annotation: string | null,
    ) =>
      request<SignalEntityVersion>(
        `/signals/entities/${encodeURIComponent(slug)}/versions/${encodeURIComponent(version)}/annotation`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ annotation }),
        },
      ),
    replicateVersion: (
      slug: string,
      body: {
        source_version: string;
        target_version: string;
        confirm_non_empty_target?: boolean;
      },
    ) =>
      request<SignalVersionReplicateResult>(
        `/signals/entities/${encodeURIComponent(slug)}/versions/replicate`,
        {
          method: "POST",
          headers: adminKeyHeaders(),
          body: JSON.stringify(body),
        },
      ),
    setActiveVersions: (
      slug: string,
      body: {
        active_read_version?: string;
        active_write_version?: string;
      },
    ) =>
      request<SignalEntity>(
        `/signals/entities/${encodeURIComponent(slug)}/versions/active`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify(body),
        },
      ),
    setNextVersion: (slug: string, next_version: string) =>
      request<SignalEntity>(
        `/signals/entities/${encodeURIComponent(slug)}/versions/next`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ next_version }),
        },
      ),
    deleteRows: (slug: string, keys: string[], version?: string) =>
      request<SignalRowDeleteResult>(
        `/signals/entities/${encodeURIComponent(slug)}/rows/delete`,
        {
          method: "POST",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ keys, version }),
        },
      ),
    analyze: (
      slug: string,
      body: {
        sample_size?: number;
        key_prefix?: string;
        regenerate_plan?: boolean;
        plan_prompt_suffix?: string;
      } = {},
    ) =>
      request<FeatureAnalyzeResult>(
        `/signals/entities/${encodeURIComponent(slug)}/analyze`,
        {
          method: "POST",
          headers: adminKeyHeaders(),
          body: JSON.stringify(body),
        },
      ),
    getLatestFeaturePlan: (slug: string) =>
      request<FeaturePlan>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-plan/latest`,
      ),
    listFeaturePlanVersions: (slug: string) =>
      request<FeaturePlan[]>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-plan/versions`,
      ),
    updateFeaturePlan: (slug: string, dsl: Record<string, unknown>) =>
      request<FeaturePlan>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-plan`,
        {
          method: "PUT",
          headers: adminKeyHeaders(),
          body: JSON.stringify({ dsl }),
        },
      ),
    getLatestFeatureStack: (slug: string) =>
      request<FeatureStackSnapshot>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-stack/latest`,
      ),
    listFeatureStacks: (slug: string, limit = 50) =>
      request<FeatureStackSnapshot[]>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-stack?limit=${limit}`,
      ),
    executeFeatureStack: (
      slug: string,
      body: {
        sample_size?: number;
        key_prefix?: string;
        regenerate_plan?: boolean;
        dsl?: Record<string, unknown>;
        plan_prompt_suffix?: string;
      } = {},
    ) =>
      request<FeatureStackExecuteResult>(
        `/signals/entities/${encodeURIComponent(slug)}/feature-stack/execute`,
        {
          method: "POST",
          headers: adminKeyHeaders(),
          body: JSON.stringify(body),
        },
      ),
  },
  ops: {
    artifacts: {
      summary: () =>
        request<ArtifactSummary>("/ops/artifacts/summary", {
          headers: adminKeyHeaders(),
        }),
      preview: (body: ArtifactPurgeRequestBody) =>
        request<ArtifactPurgeReport>("/ops/artifacts/preview", {
          method: "POST",
          body: JSON.stringify({ ...body, confirm: false }),
          headers: adminKeyHeaders(),
        }),
      purge: (body: ArtifactPurgeRequestBody) =>
        request<ArtifactPurgeReport>("/ops/artifacts/purge", {
          method: "POST",
          body: JSON.stringify({ ...body, confirm: true }),
          headers: adminKeyHeaders(),
        }),
    },
  },
  migration: {
    getConfig: () => request<MigrationConfig>("/migration/config"),
    getDevEntity: (body: {
      slug: string;
      dev_admin_key: string;
      dev_base_url?: string | null;
    }) =>
      request<SignalMigrationDevEntityInfo>("/migration/signal/dev-entity", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    signalDryRun: (body: SignalMigrationRequestBody) =>
      request<SignalMigrationDryRunResult>("/migration/signal/dry-run", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    signalExecute: (body: SignalMigrationRequestBody) =>
      request<SignalMigrationExecuteResult>("/migration/signal/execute", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  },
};

export interface NodeEnvSummary {
  id: string;
  name: string;
  description: string | null;
  variable_count: number;
  created_at: string;
  updated_at: string;
}

export interface NodeEnvVariableItem {
  key: string;
  value: string;
  value_masked: string | null;
  is_secret: boolean;
}

export interface NodeEnvDetail extends NodeEnvSummary {
  variables: NodeEnvVariableItem[];
}
