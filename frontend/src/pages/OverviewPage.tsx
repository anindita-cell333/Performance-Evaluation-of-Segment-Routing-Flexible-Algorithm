import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type { HealthResponse, OverviewResponse } from "../types/api";

interface OverviewPageProps {
  health: HealthResponse | null;
  onNavigate: (tab: "explorer" | "experiments" | "validation" | "demo") => void;
}

export const OverviewPage: React.FC<OverviewPageProps> = ({ health, onNavigate }) => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    apiClient
      .getOverview()
      .then((res) => {
        if (active) {
          setData(res);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load overview");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) {
    return <div className="card">Loading saved experiment overview from Go API...</div>;
  }
  if (error) {
    return <div className="alert alert-danger">Error loading overview: {error}</div>;
  }
  if (!data) return null;

  const km = data.key_metrics;

  return (
    <div>
      {!data.results_present && (
        <div className="alert alert-danger">
          <strong>Saved outputs missing:</strong> Run <code>python run_all.py</code> to generate{" "}
          <code>results/*.csv</code>, <code>figures/</code>, and <code>report/report.pdf</code>. Missing:{" "}
          {data.missing_artifacts.join(", ")}
        </div>
      )}
      {data.results_present && data.stale_warning && (
        <div className="alert alert-warn">
          <strong>Stale output notice:</strong> {data.stale_reason}
        </div>
      )}

      <div className="card">
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", gap: 8, alignItems: "center" }}>
          <div>
            <h2 style={{ marginBottom: 4 }}>{data.meta.title}</h2>
            <div className="muted">
              {data.meta.course} • {data.meta.institution} ({data.meta.date})
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <span className="badge badge-saved">Data Source: Saved 15-Seed Experiments</span>
            {health?.python_available ? (
              <span className="badge badge-live">Python Bridge Ready ({health.python_executable})</span>
            ) : (
              <span className="badge badge-danger">Python Bridge Unavailable</span>
            )}
          </div>
        </div>
        <p style={{ marginTop: 12, marginBottom: 10 }}>
          <strong>Project Objective:</strong> Evaluate SR-MPLS Flexible Algorithm (RFC 9350) across
          delay-optimized and IGP-cost-optimized planes alongside default Algorithm 0, quantifying path
          latency gains, partition effects under link-colour exclusions and partial router deployment,
          and per-router LFIB/SPF state overhead.
        </p>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <button className="btn btn-primary" onClick={() => onNavigate("explorer")}>
            Open Interactive Network Explorer
          </button>
          <button className="btn" onClick={() => onNavigate("experiments")}>
            Explore 3 Parameter Sweeps
          </button>
          <button className="btn" onClick={() => onNavigate("demo")}>
            Launch Live Demo Mode
          </button>
        </div>
      </div>

      {/* Key Measured Results (from saved CSVs via report_metrics.json) */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 10 }}>
          <h2 style={{ margin: 0 }}>Key Measured Results (Saved Baseline &amp; Sweeps)</h2>
          <span className="badge badge-saved">Saved CSVs (n={km.n_seeds ?? 15} seeds, master=20260705)</span>
        </div>
        {Object.keys(km).length === 0 ? (
          <div className="alert alert-warn">
            No summary metrics found yet. Run <code>python run_all.py</code> first.
          </div>
        ) : (
          <div className="grid-4">
            <div className="kpi-box">
              <div className="kpi-label">Algo 128 Delay Cut (0% Excl.)</div>
              <div className="kpi-value">{km.a128_0pct_red_pct}%</div>
              <div className="kpi-note">
                ± {km.a128_0pct_red_ci}% (95% CI) • {km.a128_0pct_red_ms} ms saved
              </div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">Algo 128 Delay Cut (15% Excl.)</div>
              <div className="kpi-value">{km.a128_15pct_red_pct}%</div>
              <div className="kpi-note">
                ± {km.a128_15pct_red_ci}% • Algo 129: {km.a129_15pct_red_pct}%
              </div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">50% Support Reachability</div>
              <div className="kpi-value">
                {km.a128_sup50_part}% / {km.a128_sup50_net}%
              </div>
              <div className="kpi-note">Participant [P(P-1)] / Network-wide [N(N-1)]</div>
            </div>
            <div className="kpi-box">
              <div className="kpi-label">LFIB Growth per Flex-Algo</div>
              <div className="kpi-value">+{km.lfib_marginal_2}</div>
              <div className="kpi-note">
                Prefix entries/algo ({km.lfib_pref_0} → {km.lfib_pref_4}) • +1 SPF run
              </div>
            </div>
          </div>
        )}
      </div>

      <div className="grid-2">
        {/* Algorithm Definitions (T2) */}
        <div className="card">
          <h2>Flexible Algorithm Definitions (Table T2)</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Algo</th>
                  <th>Metric</th>
                  <th>Exclude</th>
                  <th>SRGB Start</th>
                  <th>Description</th>
                </tr>
              </thead>
              <tbody>
                {data.fads.map((row, idx) => (
                  <tr key={idx}>
                    <td className="mono">
                      <strong>{row.algo_id}</strong>
                    </td>
                    <td>{row.metric_type}</td>
                    <td>{row.exclude_colors}</td>
                    <td className="mono">{row.srgb_start}</td>
                    <td>{row.description}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Topology & Seed Parameters (T1) */}
        <div className="card">
          <h2>Baseline Topology &amp; Seed Assumptions (Table T1)</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Parameter</th>
                  <th>Value</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                {data.baseline_params.map((row, idx) => (
                  <tr key={idx}>
                    <td>
                      <strong>{row.parameter}</strong>
                    </td>
                    <td className="mono">{row.value}</td>
                    <td>{row.notes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>

      {/* Deliverables & Provenance */}
      <div className="card">
        <h2>Project Deliverables &amp; Source Links</h2>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, marginBottom: 10 }}>
          {data.artifacts.map((art) => (
            <a
              key={art.key}
              className="btn"
              href={art.available ? art.url : undefined}
              target="_blank"
              rel="noreferrer"
              style={!art.available ? { opacity: 0.5, pointerEvents: "none" } : undefined}
            >
              {art.label} {art.available ? `(${Math.max(1, Math.round(art.size_bytes / 1024))} KB)` : "(Missing)"}
            </a>
          ))}
        </div>
        <div className="muted">
          Authors: {data.meta.authors.map((a) => `${a.name} (${a.id})`).join(" | ")} • Repository:{" "}
          <span className="mono">{data.meta.github_url}</span>
        </div>
      </div>
    </div>
  );
};
