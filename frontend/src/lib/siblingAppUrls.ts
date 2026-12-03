function isLocalHost(): boolean {
  const host = window.location.hostname;
  return host === "localhost" || host === "127.0.0.1";
}

/** Optional Model Lounge UI. Set window.__CONFIG__.MODEL_LOUNGE_URL to override. */
export function getModelLoungeUrl(): string | null {
  const configured = window.__CONFIG__?.MODEL_LOUNGE_URL;
  if (configured) return configured;
  if (import.meta.env.DEV || isLocalHost()) {
    return "http://localhost:3042";
  }
  return null;
}
