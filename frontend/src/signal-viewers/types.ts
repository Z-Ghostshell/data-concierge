import type { FC } from "react";
import type { SignalRow } from "../api/client";

export type InspectorEvent =
  | { type: "open_url"; url: string }
  | { type: "open_maps"; lat: number; lng: number; label?: string }
  | { type: "copy"; text: string; label?: string }
  | { type: "navigate_run"; runId: string };

export interface InspectorCardProps {
  row: SignalRow;
  onEvent: (event: InspectorEvent) => void;
}

export interface SignalInspectorDefinition {
  id: string;
  label: string;
  description?: string;
  matches?: (row: SignalRow) => boolean;
  Card: FC<InspectorCardProps>;
}

export type DispatchInspectorEventOptions = {
  navigate?: (path: string) => void;
};
