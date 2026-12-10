import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import type { ValidationResponse } from "../types/api";

const EXPECTED_6NODE = [
  { algo: 0, path: "0->5->3", cost: 4, delay: "2.0 ms", r0_lfib: 5, r5_lfib: 5, spf: "R0=3 / R5=2" },
  { algo: 128, path: "0->4->3", cost: 20, delay: "4.0 ms", r0_lfib: 4, r5_lfib: 0, spf: "R0=3 / R5=2" },
  { algo: 129, path: "0->1->2->3", cost: 6, delay: "30.0 ms", r0_lfib: 5, r5_lfib: 5, spf: "R0=3 / R5=2" },
];

export const ValidationPage: React.FC = () => {
  const [data, setData] = useState<ValidationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [liveLoading, setLiveLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadValidation = (live: boolean) => {
    if (live) setLiveLoading(true);
    else setLoading(true);
    setError(null);
    apiClient
      .getValidation(live)
      .then((res) => setData(res))
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Failed to load validation"))
      .finally(() => {
        setLoading(false);
        setLiveLoading(false);
      });
  };

  useEffect(() => {
    loadValidation(false);
  }, []);

  if (loading) return <div className="card">Loading implementation pipeline and validation artifacts...</div>;
  if (error) return <div className="alert alert-danger">Validation error: {error}</div>;
  if (!data) return null;

  return (
    <div>
      {!data.results_present && (
        <div className="alert alert-danger">
          <strong>Generated outputs missing:</strong> Run <code>python run_all.py</code>. Missing:{" "}
          {data.missing_artifacts.join(", ")}
        </div>
      )}
      {data.results_present && data.stale_warning && (
        <div className="alert alert-warn">
          <strong>Stale results notice:</strong> {data.stale_reason}
        </div>
      )}

      {/* 6-Stage Simulation Pipeline */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Simulator Architecture &amp; Execution Pipeline</h2>
            <div className="muted">
              Every protocol step is custom Python; NetworkX is restricted solely to Step 3 (<code>src/flexalgo/spf.py</code>).
            </div>
          </div>
          <span className="badge badge-saved">Compliance: NetworkX in spf.py only</span>
        </div>

        <div className="pipeline-row">
          <div className="pipeline-step">
            <strong>1. Topology Generation</strong>
            <span className="muted"><code>topology.py</code>: Waxman graph, spanning tree, own BFS connectivity, colours, support flags.</span>
          </div>
          <span className="pipeline-arrow">→</span>
          <div className="pipeline-step">
            <strong>2. Support &amp; Colour Pruning</strong>
            <span className="muted"><code>pruning.py</code>: Pure-Python filtering of unsupported routers &amp; excluded-colour links.</span>
          </div>
          <span className="pipeline-arrow">→</span>
          <div className="pipeline-step">
            <strong>3. Per-Algorithm SPF</strong>
            <span className="muted"><code>spf.py</code>: <code>nx.single_source_dijkstra</code> on pruned subgraph + lowest-next-hop tie-break.</span>
          </div>
          <span className="pipeline-arrow">→</span>
          <div className="pipeline-step">
            <strong>4. SID Allocation</strong>
            <span className="muted"><code>sid.py</code>: Unique SRGB Prefix-SIDs (<code>16000 + offset·N + r</code>) &amp; Adj-SIDs.</span>
          </div>
          <span className="pipeline-arrow">→</span>
          <div className="pipeline-step">
            <strong>5. LFIB / SPF State</strong>
            <span className="muted"><code>state.py</code>: Remote reachable Prefix-SIDs, local Adj-SIDs, and actual SPF counts.</span>
          </div>
          <span className="pipeline-arrow">→</span>
          <div className="pipeline-step">
            <strong>6. Aggregate Metrics</strong>
            <span className="muted"><code>metrics.py</code> &amp; <code>stats.py</code>: Delay reduction, dual reachability, 95% Student-t CIs.</span>
          </div>
        </div>
      </div>

      {/* Hand-Checkable 6-Node Baseline Validation */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Hand-Checkable 6-Node Baseline Validation (Pair R0 → R3)</h2>
            <div className="muted">
              Router R5 does not support Algo 128; link (0, 5) is coloured red (cost 2, delay 1.0 ms). Compare manual expectation vs. simulator output.
            </div>
          </div>
          <button className="btn btn-primary" onClick={() => loadValidation(true)} disabled={liveLoading}>
            {liveLoading ? "Running Live Python Check..." : "Run Live Python 6-Node Check"}
          </button>
        </div>

        {data.live_check_error && (
          <div className="alert alert-danger">Live 6-node check failed: {data.live_check_error}</div>
        )}
        {data.live_check_ran && data.live_6node_result && (
          <div className={`alert ${data.live_6node_result.all_passed ? "alert-ok" : "alert-danger"}`}>
            <strong>Live Python Bridge Result:</strong>{" "}
            {data.live_6node_result.all_passed
              ? "ALL 3 ALGORITHMS MATCH HAND-CALCULATED EXPECTATIONS EXACTLY."
              : "Mismatch detected against hand calculations!"}
          </div>
        )}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Algo</th>
                <th>Expected Path (0→3)</th>
                <th>Saved Actual Path</th>
                <th>Expected Cost / Delay</th>
                <th>Actual Cost / Delay</th>
                <th>Expected R0/R5 LFIB</th>
                <th>Actual R0/R5 LFIB</th>
                <th>SPF Runs (R0/R5)</th>
              </tr>
            </thead>
            <tbody>
              {EXPECTED_6NODE.map((exp) => {
                const saved = data.saved_6node_rows.find((r) => Number(r.algo_id) === exp.algo);
                const live = data.live_6node_result?.checks.find((c) => c.algo_id === exp.algo);
                return (
                  <tr key={exp.algo}>
                    <td className="mono">
                      <strong>Algo {exp.algo}</strong>
                    </td>
                    <td className="mono">{exp.path}</td>
                    <td className="mono">
                      {live
                        ? `${live.actual.path_0_3.join("->")} (live)`
                        : saved
                          ? String(saved.path_0_to_3)
                          : "Missing CSV"}
                    </td>
                    <td className="mono">
                      {exp.cost} / {exp.delay}
                    </td>
                    <td className="mono">
                      {saved
                        ? `${saved.path_0_to_3_cost} / ${Number(saved.path_0_to_3_delay_ms).toFixed(1)} ms`
                        : "—"}
                    </td>
                    <td className="mono">
                      {exp.r0_lfib} / {exp.r5_lfib}
                    </td>
                    <td className="mono">
                      {saved ? `${saved.router0_prefix_lfib} / ${saved.router5_prefix_lfib}` : "—"}
                    </td>
                    <td className="mono">
                      {saved
                        ? `${saved.router0_total_spf_runs} / ${saved.router5_total_spf_runs} (exp ${exp.spf})`
                        : exp.spf}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      {/* Dated Verification & Audit Log */}
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Recorded Verification &amp; Audit Status (<code>VERIFICATION.md</code>)</h2>
            <div className="muted">
              Reflects dated verification logs stored in the repository (not fabricated live status).
            </div>
          </div>
          <a className="btn" href="/api/artifacts/verification_md" target="_blank" rel="noreferrer">
            Open Full VERIFICATION.md
          </a>
        </div>

        {data.audit_passes.length === 0 ? (
          <div className="alert alert-warn">No parsed audit passes found in VERIFICATION.md.</div>
        ) : (
          <div className="grid-3">
            {data.audit_passes.map((p, idx) => (
              <div key={idx} className="kpi-box">
                <div style={{ fontWeight: 700, color: "#0b2545", marginBottom: 4 }}>{p.pass_title}</div>
                <div className="muted" style={{ marginBottom: 6 }}>
                  Recorded: <span className="mono">{p.timestamp || "Undated"}</span>
                </div>
                <div style={{ fontSize: 12, marginBottom: 6 }}>{p.summary}</div>
                <ul style={{ margin: 0, paddingLeft: 16, fontSize: 11.5 }}>
                  {p.checks.slice(0, 6).map((c, ci) => (
                    <li key={ci}>{c}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
