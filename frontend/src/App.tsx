import React, { useEffect, useState } from "react";
import { apiClient } from "./api/client";
import { DemoPage } from "./pages/DemoPage";
import { ExperimentsPage } from "./pages/ExperimentsPage";
import { ExplorerPage } from "./pages/ExplorerPage";
import { OverviewPage } from "./pages/OverviewPage";
import { ValidationPage } from "./pages/ValidationPage";
import type { DatasetDescriptor, HealthResponse } from "./types/api";

type TabId = "overview" | "explorer" | "experiments" | "validation" | "demo";

export const App: React.FC = () => {
  const [tab, setTab] = useState<TabId>("overview");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [datasets, setDatasets] = useState<DatasetDescriptor[]>([]);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    apiClient
      .getHealth()
      .then((h) => {
        setHealth(h);
        setHealthError(null);
      })
      .catch((err: unknown) => {
        setHealthError(err instanceof Error ? err.message : "Backend unreachable");
      });
    apiClient
      .getOverview()
      .then((ov) => setDatasets(ov.available_datasets))
      .catch(() => undefined);
  }, []);

  const tabs: Array<{ id: TabId; label: string }> = [
    { id: "overview", label: "1. Overview" },
    { id: "explorer", label: "2. Interactive Network Explorer" },
    { id: "experiments", label: "3. Experiment Explorer" },
    { id: "validation", label: "4. Implementation & Validation" },
    { id: "demo", label: "5. Demo Mode" },
  ];

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="top-bar-inner">
          <div>
            <h1 className="brand-title">SR-MPLS Flexible Algorithm (Flex-Algo) Evaluation Dashboard</h1>
            <p className="brand-sub">
              CSE705 Course Project • Authoritative Python Simulator + Go API + TypeScript Frontend
            </p>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center", flexWrap: "wrap" }}>
            {health ? (
              <span className={`badge ${health.results_present ? "badge-live" : "badge-warn"}`}>
                Go API Connected • {health.results_present ? "Saved Results Loaded" : "Saved Results Missing"}
              </span>
            ) : (
              <span className="badge badge-danger">API Offline</span>
            )}
          </div>
        </div>
      </header>

      <nav className="nav-tabs" aria-label="Dashboard sections">
        <div className="nav-tabs-inner">
          {tabs.map((t) => (
            <button
              key={t.id}
              className={`nav-tab ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </nav>

      <main className="main-content">
        {healthError && (
          <div className="alert alert-danger">
            <strong>Backend connection error:</strong> {healthError}. Start the Go server with{" "}
            <code>go run ./cmd/server</code> inside <code>backend/</code>.
          </div>
        )}

        {tab === "overview" && <OverviewPage health={health} onNavigate={setTab} />}
        {tab === "explorer" && <ExplorerPage />}
        {tab === "experiments" && <ExperimentsPage datasets={datasets} />}
        {tab === "validation" && <ValidationPage />}
        {tab === "demo" && <DemoPage />}
      </main>
    </div>
  );
};

export default App;
