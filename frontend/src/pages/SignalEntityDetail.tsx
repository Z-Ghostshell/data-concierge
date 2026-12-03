import { ChevronLeft } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  api,
  SignalEntity,
  SignalRow,
  SignalViewerDefinition,
} from "../api/client";
import SignalEntityModeNav from "../components/SignalEntityModeNav";
import { ensureAdminKey, hasAdminKey } from "../lib/adminKey";
import { SINGLE_LIST_TABLE_INSPECTOR_ID } from "../signal-viewers/registry";
import SignalRecordCard from "./signal-viewer/SignalRecordCard";
import SignalSingleListTable from "./signal-viewer/SignalSingleListTable";
import SignalVersionsTab from "./signal-viewer/SignalVersionsTab";
import SignalViewerMetadataTab from "./signal-viewer/SignalViewerMetadataTab";
import SignalViewerToolbar from "./signal-viewer/SignalViewerToolbar";

const PAGE_SIZE = 50;

type PageTab = "viewer" | "metadata" | "versions";

export default function SignalEntityDetail() {
  const { slug = "" } = useParams<{ slug: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const [pageTab, setPageTab] = useState<PageTab>("viewer");
  const [entity, setEntity] = useState<SignalEntity | null>(null);
  const [rows, setRows] = useState<SignalRow[]>([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [keyPrefix, setKeyPrefix] = useState("");
  const [jsonSearch, setJsonSearch] = useState("");
  const [inspectors, setInspectors] = useState<SignalViewerDefinition[]>([]);
  const [selectedInspectorId, setSelectedInspectorId] =
    useState("generic_json");
  const [savedInspectorId, setSavedInspectorId] = useState("generic_json");
  const [savingInspector, setSavingInspector] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [refreshToken, setRefreshToken] = useState(0);

  const browsedVersion = useMemo(() => {
    const fromUrl = searchParams.get("version")?.trim();
    if (fromUrl) return fromUrl;
    return entity?.active_read_version ?? "0.0.0";
  }, [searchParams, entity?.active_read_version]);

  const setBrowsedVersion = (version: string) => {
    const next = new URLSearchParams(searchParams);
    if (version === entity?.active_read_version) {
      next.delete("version");
    } else {
      next.set("version", version);
    }
    setSearchParams(next, { replace: true });
    setOffset(0);
  };

  const reloadRows = () => {
    setRefreshToken((value) => value + 1);
  };

  const isSingleListTable =
    selectedInspectorId === SINGLE_LIST_TABLE_INSPECTOR_ID;
  const activeJsonSearch = isSingleListTable ? jsonSearch.trim() : "";

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    setError(null);
    const versionParam = searchParams.get("version")?.trim() || undefined;
    const rowParams = {
      limit: PAGE_SIZE,
      offset,
      key_prefix: keyPrefix.trim() || undefined,
      version: versionParam,
    };
    Promise.all([
      api.signals.getEntity(slug),
      api.signals.getViewerConfig(slug),
      activeJsonSearch
        ? api.signals.searchRows(slug, {
            q: activeJsonSearch,
            scope: "json",
            ...rowParams,
          })
        : api.signals.listRows(slug, rowParams),
    ])
      .then(([ent, viewer, page]) => {
        setEntity(ent);
        setInspectors(viewer.available_inspectors);
        setSelectedInspectorId(viewer.inspector_id);
        setSavedInspectorId(viewer.inspector_id);
        setRows(page.items);
        setTotal(page.total);
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)))
      .finally(() => setLoading(false));
  }, [slug, offset, keyPrefix, activeJsonSearch, refreshToken, searchParams]);

  const handleKeyPrefixChange = (value: string) => {
    setKeyPrefix(value);
    setOffset(0);
  };

  const handleJsonSearchChange = (value: string) => {
    setJsonSearch(value);
    setOffset(0);
  };

  const handleInspectorChange = (id: string) => {
    setSelectedInspectorId(id);
    if (id !== SINGLE_LIST_TABLE_INSPECTOR_ID) {
      setJsonSearch("");
    }
  };

  const saveInspector = async () => {
    if (!slug) return;
    if (!hasAdminKey()) {
      const ok = await ensureAdminKey();
      if (!ok) return;
    }
    setSavingInspector(true);
    setError(null);
    try {
      const config = await api.signals.setViewerConfig(slug, {
        inspector_id: selectedInspectorId,
      });
      setSavedInspectorId(config.inspector_id);
      setInspectors(config.available_inspectors);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setSavingInspector(false);
    }
  };

  if (loading) {
    return (
      <div className="text-slate-500 py-12 text-center">
        Loading signal rows...
      </div>
    );
  }

  if (error && !entity) {
    return (
      <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3">
        {error}
      </div>
    );
  }

  if (!entity) {
    return (
      <div>
        <Link
          to="/signals"
          className="text-sm text-concierge-600 hover:underline flex items-center gap-1 mb-4"
        >
          <ChevronLeft className="w-4 h-4" />
          Back to Signals
        </Link>
        <p className="text-slate-600">Entity not found.</p>
      </div>
    );
  }

  const inspectorDirty = selectedInspectorId !== savedInspectorId;
  const versionOptions =
    entity.available_versions.length > 0
      ? entity.available_versions
      : [entity.active_read_version];
  const browsingNonActiveRead = browsedVersion !== entity.active_read_version;

  return (
    <div>
      <Link
        to="/signals"
        className="text-sm text-concierge-600 hover:underline flex items-center gap-1 mb-4"
      >
        <ChevronLeft className="w-4 h-4" />
        Back to Signals
      </Link>

      <div className="flex flex-wrap items-center gap-2 mb-2">
        <SignalEntityModeNav slug={entity.slug} mode="viewer" />
        <span className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
          {entity.entity_type}
        </span>
        {browsingNonActiveRead ? (
          <span className="text-xs bg-amber-100 text-amber-800 px-2 py-0.5 rounded">
            not active read
          </span>
        ) : null}
      </div>
      <p className="text-sm text-slate-600 mb-1">{entity.display_name}</p>
      <div className="flex flex-wrap items-center gap-2 mb-4">
        <p className="text-xs font-mono text-slate-500">{entity.table_name}</p>
        <select
          className="text-xs font-mono rounded border border-slate-300 px-2 py-1 bg-white text-slate-700"
          value={browsedVersion}
          onChange={(e) => setBrowsedVersion(e.target.value)}
          aria-label="Signal data version"
        >
          {versionOptions.map((v) => (
            <option key={v} value={v}>
              {v}
            </option>
          ))}
        </select>
      </div>

      <div className="border-b border-slate-200 mb-6">
        <div className="flex gap-4">
          {(["viewer", "metadata", "versions"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setPageTab(tab)}
              className={`border-b-2 -mb-px py-2 text-sm font-medium capitalize ${
                pageTab === tab
                  ? "border-concierge-600 text-concierge-700"
                  : "border-transparent text-slate-500 hover:text-slate-700"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {error ? (
        <div className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg px-4 py-3 mb-4">
          {error}
        </div>
      ) : null}

      {pageTab === "viewer" ? (
        <>
          <SignalViewerToolbar
            keyPrefix={keyPrefix}
            onKeyPrefixChange={handleKeyPrefixChange}
            jsonSearch={jsonSearch}
            onJsonSearchChange={handleJsonSearchChange}
            showJsonSearch={isSingleListTable}
            total={total}
            limit={PAGE_SIZE}
            offset={offset}
            onOffsetChange={setOffset}
            inspectors={inspectors}
            selectedInspectorId={selectedInspectorId}
            onInspectorChange={handleInspectorChange}
            onSaveInspector={saveInspector}
            savingInspector={savingInspector}
            inspectorDirty={inspectorDirty}
          />

          {rows.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-white px-4 py-12 text-center text-slate-500">
              {activeJsonSearch
                ? `No rows match "${activeJsonSearch}" in version ${browsedVersion}.`
                : `No rows in version ${browsedVersion}. Run a pipeline with sink.signal_upsert for this entity, or switch version.`}
            </div>
          ) : isSingleListTable ? (
            <SignalSingleListTable
              entity={entity}
              rows={rows}
              browsedVersion={browsedVersion}
              onRowDeleted={reloadRows}
            />
          ) : (
            <div className="space-y-4">
              {rows.map((row) => (
                <SignalRecordCard
                  key={row.signal_key}
                  entitySlug={entity.slug}
                  browsedVersion={browsedVersion}
                  row={row}
                  inspectorId={selectedInspectorId}
                  keyHint={entity.key_hint}
                  onRowUpdated={reloadRows}
                  onRowDeleted={reloadRows}
                />
              ))}
            </div>
          )}
        </>
      ) : pageTab === "metadata" ? (
        <SignalViewerMetadataTab
          entity={entity}
          rows={rows}
          total={total}
          browsedVersion={browsedVersion}
          inspectors={inspectors}
          savedInspectorId={savedInspectorId}
          onRowsDeleted={reloadRows}
        />
      ) : (
        <SignalVersionsTab
          slug={slug}
          entity={entity}
          onEntityUpdated={setEntity}
        />
      )}
    </div>
  );
}
