/// <reference types="vite/client" />

interface Window {
  __CONFIG__: {
    API_BASE_URL: string;
    MIGRATION_ENABLED?: boolean;
    MODEL_LOUNGE_URL?: string;
  };
}
