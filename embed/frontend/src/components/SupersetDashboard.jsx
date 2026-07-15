import { useEffect, useRef, useState } from "react";
import { embedDashboard } from "@superset-ui/embedded-sdk";

const SUPERSET_DOMAIN = import.meta.env.VITE_SUPERSET_DOMAIN;
const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

// Called by the SDK on mount and again automatically before each token expiry.
async function fetchGuestToken(embeddedId) {
  const params = new URLSearchParams({ dashboard_id: embeddedId });
  const res = await fetch(`${BACKEND_URL}/api/guest-token?${params}`);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Guest token request failed (${res.status})`);
  }
  const { token } = await res.json();
  return token;
}

export default function SupersetDashboard({ embeddedId }) {
  const mountRef = useRef(null);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    setStatus("loading");
    setError("");

    // React StrictMode runs effects twice in dev; the flag + unmount keep a
    // single iframe mounted.
    let cancelled = false;
    let dashboard = null;

    embedDashboard({
      id: embeddedId,
      supersetDomain: SUPERSET_DOMAIN,
      mountPoint: mountRef.current,
      fetchGuestToken: () => fetchGuestToken(embeddedId),
      dashboardUiConfig: {
        hideTitle: false,
        hideTab: false,
        filters: { expanded: false },
      },
    })
      .then((d) => {
        if (cancelled) {
          d.unmount();
          return;
        }
        dashboard = d;
        setStatus("ready");
      })
      .catch((err) => {
        if (!cancelled) {
          setStatus("error");
          setError(err?.message || String(err));
        }
      });

    return () => {
      cancelled = true;
      dashboard?.unmount();
    };
  }, [embeddedId]);

  return (
    <div className="dashboard-wrapper">
      {status === "loading" && <p className="dashboard-status">Loading dashboard…</p>}
      {status === "error" && (
        <div className="dashboard-status dashboard-error">
          <strong>Could not load the dashboard</strong>
          <p>{error}</p>
        </div>
      )}
      <div
        ref={mountRef}
        className="dashboard-mount"
        style={{ display: status === "error" ? "none" : "block" }}
      />
    </div>
  );
}
