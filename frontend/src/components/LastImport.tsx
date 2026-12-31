// When the ERP's files were last imported, on every screen (Slice 24, D-181). All data is synthetic.
import { useEffect } from "react";
import { api, call } from "../api/client";
import { moment } from "../format";
import { useLoad } from "../useLoad";

const REFRESH_MS = 60_000;

/** One sentence, or nothing while it loads. A failed request says so: an old time would mislead. */
export function useLastImport(): string {
  const load = useLoad(() => call(api.GET("/api/last-import/")), []);
  const { reload } = load;
  useEffect(() => {
    const timer = window.setInterval(reload, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [reload]);
  if (load.state === "loading") return "";
  if (load.state === "error") return "ERP import time not known";
  return load.data.imported_at ? `ERP data imported ${moment(load.data.imported_at)}` : "No ERP data imported yet";
}
