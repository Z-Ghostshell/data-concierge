import { useEffect, useState } from "react";
import { hasAdminKey } from "../lib/adminKey";

export function useAdminKeyReady(): boolean {
  const [ready, setReady] = useState(hasAdminKey());

  useEffect(() => {
    const sync = () => setReady(hasAdminKey());
    sync();
    window.addEventListener("data-concierge-admin-key-changed", sync);
    return () =>
      window.removeEventListener("data-concierge-admin-key-changed", sync);
  }, []);

  return ready;
}
