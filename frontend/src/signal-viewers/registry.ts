import type { SignalRow } from "../api/client";
import GenericJsonCard from "./inspectors/GenericJsonCard";
import type { SignalInspectorDefinition } from "./types";

export const DEFAULT_INSPECTOR_ID = "generic_json";
export const SINGLE_LIST_TABLE_INSPECTOR_ID = "single_list_table";

const REGISTRY: Record<string, SignalInspectorDefinition> = {
  single_list_table: {
    id: SINGLE_LIST_TABLE_INSPECTOR_ID,
    label: "Single List Table",
    description:
      "All records in one table with JSON keyword search and per-row delete.",
    Card: GenericJsonCard,
  },
  generic_json: {
    id: "generic_json",
    label: "Generic JSON",
    description: "Formatted JSON payload with key metadata.",
    Card: GenericJsonCard,
  },
};

export function getInspector(id: string): SignalInspectorDefinition {
  return REGISTRY[id] ?? REGISTRY[DEFAULT_INSPECTOR_ID];
}

export function resolveInspectorForRow(
  inspectorId: string,
  row: SignalRow,
): { inspector: SignalInspectorDefinition; mismatched: boolean } {
  const inspector = getInspector(inspectorId);
  if (inspector.matches && !inspector.matches(row)) {
    return { inspector: REGISTRY[DEFAULT_INSPECTOR_ID], mismatched: true };
  }
  return { inspector, mismatched: false };
}

export function listLocalInspectors(): SignalInspectorDefinition[] {
  return Object.values(REGISTRY);
}
