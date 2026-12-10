import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import { TopologyCanvas } from "../components/TopologyCanvas";
import type { SimulateRequest, SimulationResponse } from "../types/api";

const DEMO_DEFAULT: SimulateRequest = {
  seed: 42,
  num_routers: 12,
  num_flex_algos: 2,
  excluded_pct: 0.15,
  support_pct: 0.75,
};

export const DemoPage: React.FC = () => {
  const [req, setReq] = useState<SimulateRequest>(DEMO_DEFAULT);
  const [sim, setSim] = useState<SimulationResponse | null>(null);
  const [selectedAlgo, setSelectedAlgo] = useState<number>(128);
  const [src, setSrc] = useState<number>(3);
  const [dst, setDst] = useState<number>(9);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadScenario = (nextReq: SimulateRequest, algoOverride?: number) => {
    setReq(nextReq);
    setLoading(true);
    setError(null);
    apiClient
      .simulate(nextReq)
      .then((res) => {
        setSim(res);
        if (algoOverride !== undefined) setSelectedAlgo(algoOverride);
        // Keep default pair (3, 9) for seed=42 N=12 if reachable, else pick first reachable pair in 128
        const a128 = res.algorithms["128"];
        if (nextReq.seed === 42 && nextReq.num_routers === 12) {
          setSrc(3);
          setDst(9);
        } else if (a128) {
          for (const uStr of Object.keys(a128.paths)) {
            const dsts = Object.keys(a128.paths[uStr]);
            if (dsts.length > 0) {
              setSrc(Number(uStr));
              setDst(Number(dsts[0]));
              break;
            }
          }
        }
      })
      .catch((err: unknown) => setError(err instanceof Error ? err.message : "Demo simulation failed"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadScenario(DEMO_DEFAULT, 128);
  }, []);

  const resetDemo = () => {
    loadScenario(DEMO_DEFAULT, 128);
    setSrc(3);
    setDst(9);
  };

  const fad = sim?.fads.find((f) => f.algo_id === selectedAlgo) ?? sim?.fads[0];
  const algo0 = sim?.algorithms["0"];
  const algoFlex = sim?.algorithms[String(selectedAlgo)];
  const p0 = algo0?.paths?.[String(src)]?.[String(dst)] ?? null;
  const pFlex = algoFlex?.paths?.[String(src)]?.[String(dst)] ?? null;
  const unreach = !pFlex ? algoFlex?.unreachable_reasons?.[String(src)]?.[String(dst)] : null;

  return (
    <div>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Live Presentation Demo Mode</h2>
            <div className="muted">
              Streamlined presenter flow backed by live Python runs. Use the quick scenario buttons below during your viva.
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <span className="badge badge-live">Live Python Bridge</span>
            <button className="btn" onClick={resetDemo} disabled={loading}>
              Reset Demo Defaults
            </button>
          </div>
        </div>

        {/* 4-Step Presenter Cue Bar */}
        <div className="pipeline-row" style={{ marginBottom: 14 }}>
          <div className="pipeline-step">
            <strong>Step 1: Topology &amp; Seed</strong>
            <span className="muted">Default: N=12, seed=42, 15% red/blue links, 75% support.</span>
          </div>
          <div className="pipeline-step">
            <strong>Step 2: Compare Paths</strong>
            <span className="muted">Compare Algo 0 (amber dashed) vs Algo 128 (teal solid).</span>
          </div>
          <div className="pipeline-step">
            <strong>Step 3: Vary Support %</strong>
            <span className="muted">Toggle 50% / 75% / 100% to demonstrate partitioning live.</span>
          </div>
          <div className="pipeline-step">
            <strong>Step 4: Inspect State</strong>
            <span className="muted">Check Prefix-SID LFIB entries &amp; SPF runs per router.</span>
          </div>
        </div>

        {/* Quick Live Controls */}
        <div className="controls-row">
          <div className="field">
            <label>Seed Preset</label>
            <div style={{ display: "flex", gap: 6 }}>
              {[42, 7, 99].map((s) => (
                <button
                  key={s}
                  className={`btn btn-pill ${req.seed === s ? "active" : ""}`}
                  onClick={() => loadScenario({ ...req, seed: s })}
                  disabled={loading}
                >
                  Seed {s}
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <label>Algorithm View</label>
            <div style={{ display: "flex", gap: 6 }}>
              {(sim?.fads ?? [{ algo_id: 0 }, { algo_id: 128 }, { algo_id: 129 }]).map((f) => (
                <button
                  key={f.algo_id}
                  className={`btn btn-pill ${selectedAlgo === f.algo_id ? "active" : ""}`}
                  onClick={() => setSelectedAlgo(f.algo_id)}
                >
                  Algo {f.algo_id}
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <label>Router Support %</label>
            <div style={{ display: "flex", gap: 6 }}>
              {[0.5, 0.75, 1.0].map((sp) => (
                <button
                  key={sp}
                  className={`btn btn-pill ${Math.abs(req.support_pct - sp) < 0.01 ? "active" : ""}`}
                  onClick={() => loadScenario({ ...req, support_pct: sp })}
                  disabled={loading}
                >
                  {Math.round(sp * 100)}%
                </button>
              ))}
            </div>
          </div>

          <div className="field">
            <label>Excluded-Colour %</label>
            <div style={{ display: "flex", gap: 6 }}>
              {[0.05, 0.15, 0.3].map((ex) => (
                <button
                  key={ex}
                  className={`btn btn-pill ${Math.abs(req.excluded_pct - ex) < 0.01 ? "active" : ""}`}
                  onClick={() => loadScenario({ ...req, excluded_pct: ex })}
                  disabled={loading}
                >
                  {Math.round(ex * 100)}%
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      {sim && fad && algoFlex && (
        <div className="explorer-layout">
          <div className="card">
            <div className="controls-row" style={{ marginBottom: 10 }}>
              <div className="field" style={{ minWidth: 90 }}>
                <label htmlFor="demo-src">Source</label>
                <select id="demo-src" value={src} onChange={(e) => setSrc(Number(e.target.value))}>
                  {sim.routers.map((r) => (
                    <option key={r.id} value={r.id} disabled={r.id === dst}>
                      R{r.id}
                    </option>
                  ))}
                </select>
              </div>
              <div className="field" style={{ minWidth: 90 }}>
                <label htmlFor="demo-dst">Destination</label>
                <select id="demo-dst" value={dst} onChange={(e) => setDst(Number(e.target.value))}>
                  {sim.routers.map((r) => (
                    <option key={r.id} value={r.id} disabled={r.id === src}>
                      R{r.id}
                    </option>
                  ))}
                </select>
              </div>
              <div className="muted" style={{ paddingBottom: 6 }}>
                Active: {fad.participants.length}/{sim.config.num_routers} routers • {fad.active_links_count}/
                {sim.config.num_links} links • {fad.num_components} component(s)
              </div>
            </div>

            <TopologyCanvas
              routers={sim.routers}
              links={sim.links}
              fad={fad}
              selectedAlgoId={selectedAlgo}
              srcRouter={src}
              dstRouter={dst}
              primaryPath={pFlex?.path ?? null}
              algo0Path={p0?.path ?? null}
              compareAlgo0={true}
              showEdgeLabels={false}
              onSelectRouter={(rid) => {
                if (rid !== dst) setSrc(rid);
              }}
            />
          </div>

          <div>
            <div className="card">
              <h3>Side-by-Side Comparison: Algo 0 vs. Algo {selectedAlgo}</h3>
              {p0 && (
                <div className="kpi-box" style={{ marginBottom: 10 }}>
                  <div className="kpi-label">Algo 0 (Default IGP Baseline)</div>
                  <div className="mono" style={{ fontWeight: 700, marginTop: 4 }}>
                    {p0.path.map((x) => `R${x}`).join(" → ")}
                  </div>
                  <div className="kpi-note">
                    Delay: <strong>{p0.delay_ms.toFixed(2)} ms</strong> • IGP Cost: <strong>{p0.igp_cost}</strong> • Prefix-SID:{" "}
                    <span className="mono">{p0.dest_sid}</span>
                  </div>
                </div>
              )}

              {pFlex ? (
                <div className="kpi-box" style={{ borderColor: "#6ee7b7", background: "#ecfdf5" }}>
                  <div className="kpi-label">Algo {selectedAlgo} ({fad.metric_type})</div>
                  <div className="mono" style={{ fontWeight: 700, marginTop: 4 }}>
                    {pFlex.path.map((x) => `R${x}`).join(" → ")}
                  </div>
                  <div className="kpi-note" style={{ color: "#065f46" }}>
                    Delay: <strong>{pFlex.delay_ms.toFixed(2)} ms</strong> • IGP Cost: <strong>{pFlex.igp_cost}</strong> • Prefix-SID:{" "}
                    <span className="mono">{pFlex.dest_sid}</span>
                    {selectedAlgo !== 0 && ` • Saves ${pFlex.sids_saved} SID(s) vs Algo-0 stack`}
                  </div>
                </div>
              ) : (
                <div className="alert alert-danger">
                  <strong>Algo {selectedAlgo} Unreachable:</strong> {unreach?.message ?? "Path pruned."}
                </div>
              )}
            </div>

            <div className="card">
              <h3>Impact on Reachability &amp; Router State</h3>
              <div className="grid-2" style={{ gap: 8 }}>
                <div className="kpi-box">
                  <div className="kpi-label">Participant Reach</div>
                  <div className="kpi-value">{algoFlex.reachability_participants_pct.toFixed(1)}%</div>
                  <div className="kpi-note">{algoFlex.num_components} component(s)</div>
                </div>
                <div className="kpi-box">
                  <div className="kpi-label">Network-Wide Reach</div>
                  <div className="kpi-value">{algoFlex.reachability_network_pct.toFixed(1)}%</div>
                  <div className="kpi-note">
                    {algoFlex.reachable_pairs}/{algoFlex.total_network_pairs} pairs
                  </div>
                </div>
                <div className="kpi-box">
                  <div className="kpi-label">Mean Prefix LFIB</div>
                  <div className="kpi-value">{sim.state_summary.mean_prefix_lfib.toFixed(1)}</div>
                  <div className="kpi-note">Total incl. Adj: {sim.state_summary.mean_total_lfib.toFixed(1)}</div>
                </div>
                <div className="kpi-box">
                  <div className="kpi-label">Mean SPF Runs</div>
                  <div className="kpi-value">{sim.state_summary.mean_spf_runs.toFixed(2)}</div>
                  <div className="kpi-note">1 + supported Flex-Algos</div>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
