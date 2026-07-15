import { useEffect, useState } from "react";
import SupersetDashboard from "./components/SupersetDashboard";
import "./App.css";

const BACKEND_URL = import.meta.env.VITE_BACKEND_URL;

export default function App() {
  const [dashboards, setDashboards] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${BACKEND_URL}/api/dashboards`)
      .then((res) => {
        if (!res.ok) throw new Error(`Failed to load dashboard list (${res.status})`);
        return res.json();
      })
      .then(({ dashboards }) => {
        setDashboards(dashboards);
        if (dashboards.length > 0) selectDashboard(dashboards[0]);
      })
      .catch((err) => setError(err.message));
  }, []);

  async function selectDashboard(dashboard) {
    setError("");
    try {
      // Dashboards without an embedded UUID haven't had embedding enabled
      // yet — ask the backend to enable it, then embed.
      if (!dashboard.embedded_id) {
        const res = await fetch(
          `${BACKEND_URL}/api/dashboards/${dashboard.id}/embedded`,
          { method: "POST" }
        );
        if (!res.ok) throw new Error(`Could not enable embedding (${res.status})`);
        const { embedded_id } = await res.json();
        dashboard = { ...dashboard, embedded_id };
        setDashboards((prev) =>
          prev.map((d) => (d.id === dashboard.id ? dashboard : d))
        );
      }
      setSelected(dashboard);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="app">
      <header className="app-header">
        <h1>My App</h1>
        <label className="dashboard-picker">
          Dashboard:{" "}
          <select
            value={selected?.id ?? ""}
            onChange={(e) =>
              selectDashboard(dashboards.find((d) => d.id === Number(e.target.value)))
            }
            disabled={dashboards.length === 0}
          >
            {dashboards.length === 0 && <option value="">Loading…</option>}
            {dashboards.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title} (id {d.id})
              </option>
            ))}
          </select>
        </label>
      </header>
      <main className="app-main">
        {error && <p className="dashboard-status dashboard-error">{error}</p>}
        {selected?.embedded_id && (
          // key forces a clean remount (fresh iframe) when switching
          <SupersetDashboard key={selected.embedded_id} embeddedId={selected.embedded_id} />
        )}
      </main>
    </div>
  );
}
