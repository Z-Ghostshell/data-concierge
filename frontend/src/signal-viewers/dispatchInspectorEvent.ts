import type { DispatchInspectorEventOptions, InspectorEvent } from "./types";

export function dispatchInspectorEvent(
  event: InspectorEvent,
  opts?: DispatchInspectorEventOptions,
): void {
  switch (event.type) {
    case "open_url":
      window.open(event.url, "_blank", "noopener,noreferrer");
      break;
    case "open_maps": {
      const query = event.label
        ? encodeURIComponent(event.label)
        : `${event.lat},${event.lng}`;
      window.open(
        `https://www.google.com/maps/search/?api=1&query=${query}`,
        "_blank",
        "noopener,noreferrer",
      );
      break;
    }
    case "copy":
      void navigator.clipboard.writeText(event.text);
      break;
    case "navigate_run":
      if (opts?.navigate) {
        opts.navigate(`/runs/${event.runId}`);
      } else {
        window.location.assign(`/runs/${event.runId}`);
      }
      break;
    default:
      break;
  }
}
