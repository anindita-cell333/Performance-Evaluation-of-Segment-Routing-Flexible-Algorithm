import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import { TopologyCanvas } from "../components/TopologyCanvas";
import type { SimulateRequest, SimulationResponse } from "../types/api";

const DEFAULT_REQ: SimulateRequest = {
  seed: 42,
  num_routers: 12,
  num_flex_algos: 2,
  excluded_pct: 0.15,
  support_pct: 0.75,
};

export const ExplorerPage: React.FC = () => {
  const [form, setForm] = useState<SimulateRequest>(DEFAULT_REQ);
  const [sim, setSim] = useState<SimulationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedAlgo, setSelectedAlgo] = useState<number>(128);
  const [srcRouter, setSrcRouter] = useState<number>(3);
  const [dstRouter, setDstRouter] = useState<number>(9);
  const [clickTarget, setClickTarget] = useState<"src" | "dst">("src");
  const [compareAlgo0, setCompareAlgo0] = useState<boolean>(true);
  const [showEdgeLabels, setShowEdgeLabels] = useState<boolean>(false);

  const runSimulation = (req: SimulateRequest) => {
    setLoading(true);
    setError(null);
    apiClient
      .simulate(req)
      .then((res) => {
        setSim(res);
        const availAlgos = res.fads.map((f) => f.algo_id);
        if (!availAlgos.includes(selectedAlgo)) {
          setSelectedAlgo(availAlgos.includes(128) ? 128 : 0);
        }
        if (srcRouter >= res.config.num_routers) setSrcRouter(0);
        if (dstRouter >= res.config.num_routers) setDstRouter(res.config.num_routers - 1);
      })
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Simulation request failed");
      })
      .finally(() => {
        setLoading(false);
      });
  };

  useEffect(() => {
    runSimulation(DEFAULT_REQ);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRouterClick = (rid: number) => {
    if (clickTarget === "src") {
      if (rid !== dstRouter) setSrcRouter(rid);
      setClickTarget("dst");
    } else {
      if (rid !== srcRouter) setDstRouter(rid);
      setClickTarget("src");
    }
  };

  const fad = sim?.fads.find((f) => f.algo_id === selectedAlgo) ?? sim?.fads[0];
  const algoData = sim?.algorithms[String(selectedAlgo)];
  const algo0Data = sim?.algorithms["0"];
  const selectedPath =
    srcRouter !== dstRouter ? algoData?.paths?.[String(srcRouter)]?.[String(dstRouter)] ?? null : null;
  const algo0Path =
    srcRouter !== dstRouter ? algo0Data?.paths?.[String(srcRouter)]?.[String(dstRouter)] ?? null : null;
  const unreachableReason =
    srcRouter !== dstRouter && !selectedPath
      ? algoData?.unreachable_reasons?.[String(srcRouter)]?.[String(dstRouter)] ?? null
      : null;

  const srcLfib = sim?.lfib[String(srcRouter)] ?? [];
  const srcRouterInfo = sim?.routers.find((r) => r.id === srcRouter);

  return (
    <div>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 10 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Interactive SR-MPLS Network Explorer</h2>
            <div className="muted">
              Every topology, pruning decision, shortest path, SID, and LFIB count is computed live by Python (<code>flexalgo.bridge</code>).
            </div>
          </div>
          <span className="badge badge-live">Live Python Simulation</span>
        </div>

        <form
          className="controls-row"
          onSubmit={(e) => {
            e.preventDefault();
            runSimulation(form);
          }}
        >
          <div className="field">
            <label htmlFor="exp-seed">Seed</label>
            <input
              id="exp-seed"
              type="number"
              min={0}
              max={2147483647}
              value={form.seed}
              onChange={(e) => setForm({ ...form, seed: Number(e.target.value) })}
            />
          </div>
          <div className="field">
            <label htmlFor="exp-routers">Routers (N: 10–30)</label>
            <input
              id="exp-routers"
              type="number"
              min={10}
              max={30}
              value={form.num_routers}
              onChange={(e) => setForm({ ...form, num_routers: Number(e.target.value) })}
            />
          </div>
          <div className="field">
            <label htmlFor="exp-algos">Flex-Algos</label>
            <select
              id="exp-algos"
              value={form.num_flex_algos}
              onChange={(e) =>
                setForm({ ...form, num_flex_algos: Number(e.target.value) as 0 | 1 | 2 | 4 })
              }
            >
              <option value={0}>0 (Algo 0 only)</option>
              <option value={1}>1 (+128)</option>
              <option value={2}>2 (+128, 129)</option>
              <option value={4}>4 (+128..131)</option>
            </select>
          </div>
          <div className="field">
            <label htmlFor="exp-excl">Excluded % (0–45%)</label>
            <input
              id="exp-excl"
              type="number"
              min={0}
              max={45}
              step={5}
              value={Math.round(form.excluded_pct * 100)}
              onChange={(e) => setForm({ ...form, excluded_pct: Number(e.target.value) / 100 })}
            />
          </div>
          <div className="field">
            <label htmlFor="exp-supp">Router Support % (0–100%)</label>
            <input
              id="exp-supp"
              type="number"
              min={0}
              max={100}
              step={5}
              value={Math.round(form.support_pct * 100)}
              onChange={(e) => setForm({ ...form, support_pct: Number(e.target.value) / 100 })}
            />
          </div>
          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Running Python SPF..." : "Run Simulation"}
          </button>
        </form>
      </div>

      {error && <div className="alert alert-danger">Simulation Error: {error}</div>}

      {sim && fad && algoData && (
        <div className="explorer-layout">
          {/* Left: Topology Canvas + View Selectors */}
          <div className="card">
            <div className="controls-row" style={{ marginBottom: 12 }}>
              <div className="field">
                <label htmlFor="sel-algo">Active Algorithm View</label>
                <select
                  id="sel-algo"
                  value={selectedAlgo}
                  onChange={(e) => setSelectedAlgo(Number(e.target.value))}
                >
                  {sim.fads.map((f) => (
                    <option key={f.algo_id} value={f.algo_id}>
                      {f.name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field" style={{ minWidth: 85 }}>
                <label htmlFor="sel-src">Source (SRC)</label>
                <select
                  id="sel-src"
                  value={srcRouter}
                  onChange={(e) => setSrcRouter(Number(e.target.value))}
                >
                  {sim.routers.map((r) => (
                    <option key={r.id} value={r.id} disabled={r.id === dstRouter}>
                      R{r.id}
                    </option>
                  ))}
                </select>
              </div>

              <div className="field" style={{ minWidth: 85 }}>
                <label htmlFor="sel-dst">Dest (DST)</label>
                <select
                  id="sel-dst"
                  value={dstRouter}
                  onChange={(e) => setDstRouter(Number(e.target.value))}
                >
                  {sim.routers.map((r) => (
                    <option key={r.id} value={r.id} disabled={r.id === srcRouter}>
                      R{r.id}
                    </option>
                  ))}
                </select>
              </div>

              <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12.5, paddingBottom: 6 }}>
                <input
                  type="checkbox"
                  checked={compareAlgo0}
                  onChange={(e) => setCompareAlgo0(e.target.checked)}
                />
                Overlay Algo 0 path
              </label>

              <label style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 12.5, paddingBottom: 6 }}>
                <input
                  type="checkbox"
                  checked={showEdgeLabels}
                  onChange={(e) => setShowEdgeLabels(e.target.checked)}
                />
                Show cost/delay
              </label>
            </div>

            <div className="muted" style={{ marginBottom: 8 }}>
              Click any router on the graph to set next <strong>{clickTarget.toUpperCase()}</strong> (currently setting{" "}
              <span className="mono">{clickTarget.toUpperCase()}</span>). Pruned view:{" "}
              <strong>
                {fad.participants.length}/{sim.config.num_routers}
              </strong>{" "}
              routers, <strong>{fad.active_links_count}/{sim.config.num_links}</strong> links,{" "}
              <strong>{fad.num_components}</strong> component(s).
            </div>

            <TopologyCanvas
              routers={sim.routers}
              links={sim.links}
              fad={fad}
              selectedAlgoId={selectedAlgo}
              srcRouter={srcRouter}
              dstRouter={dstRouter}
              primaryPath={selectedPath?.path ?? null}
              algo0Path={algo0Path?.path ?? null}
              compareAlgo0={compareAlgo0}
              showEdgeLabels={showEdgeLabels}
              onSelectRouter={handleRouterClick}
            />
          </div>

          {/* Right: Path Inspector + Algorithm Stats */}
          <div>
            <div className="card">
              <h3>
                Path Inspector: R{srcRouter} → R{dstRouter} (Algo {selectedAlgo})
              </h3>
              {srcRouter === dstRouter ? (
                <div className="alert alert-warn">Select distinct source and destination routers.</div>
              ) : selectedPath ? (
                <div>
                  <div className="alert alert-ok" style={{ marginBottom: 10 }}>
                    <strong>Reachable</strong> via{" "}
                    <span className="mono">{selectedPath.path.map((x) => `R${x}`).join(" → ")}</span>
                  </div>
                  <div className="grid-2" style={{ gap: 8, marginBottom: 10 }}>
                    <div className="kpi-box">
                      <div className="kpi-label">Total Delay</div>
                      <div className="kpi-value">{selectedPath.delay_ms.toFixed(2)} ms</div>
                      {algo0Path && selectedAlgo !== 0 && (
                        <div className="kpi-note">
                          Algo 0: {algo0Path.delay_ms.toFixed(2)} ms (
                          {(algo0Path.delay_ms - selectedPath.delay_ms >= 0 ? "-" : "+") +
                            Math.abs(algo0Path.delay_ms - selectedPath.delay_ms).toFixed(2)}{" "}
                          ms)
                        </div>
                      )}
                    </div>
                    <div className="kpi-box">
                      <div className="kpi-label">Total IGP Cost</div>
                      <div className="kpi-value">{selectedPath.igp_cost}</div>
                      {algo0Path && selectedAlgo !== 0 && (
                        <div className="kpi-note">Algo 0 cost: {algo0Path.igp_cost}</div>
                      )}
                    </div>
                  </div>
                  <div className="table-wrap">
                    <table>
                      <tbody>
                        <tr>
                          <th>Destination Prefix-SID</th>
                          <td className="mono">
                            <strong>{selectedPath.dest_sid}</strong> (R{dstRouter}, Algo {selectedAlgo})
                          </td>
                        </tr>
                        <tr>
                          <th>Next-Hop from R{srcRouter}</th>
                          <td className="mono">R{selectedPath.next_hop}</td>
                        </tr>
                        <tr>
                          <th>Algo-0 Segment Stack (B1)</th>
                          <td className="mono">
                            {selectedPath.algo0_segment_list
                              .map((s) => `${s.kind === "node" ? "Node" : "Adj"}(${s.label})`)
                              .join(" → ")}
                            {selectedAlgo !== 0 && ` (saves ${selectedPath.sids_saved} SIDs vs Flex-Algo)`}
                          </td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              ) : (
                <div className="alert alert-danger">
                  <strong>Unreachable ({unreachableReason?.code ?? "unavailable"}):</strong>{" "}
                  {unreachableReason?.message ?? "No path exists in the pruned topology."}
                </div>
              )}
            </div>

            <div className="card">
              <h3>Algo {selectedAlgo} Domain Metrics</h3>
              <div className="grid-2" style={{ gap: 8 }}>
                <div className="kpi-box">
                  <div className="kpi-label">Participant Reach</div>
                  <div className="kpi-value">{algoData.reachability_participants_pct.toFixed(1)}%</div>
                  <div className="kpi-note">
                    {algoData.reachable_pairs} / {algoData.participant_pairs} pairs
                  </div>
                </div>
                <div className="kpi-box">
                  <div className="kpi-label">Network-Wide Reach</div>
                  <div className="kpi-value">{algoData.reachability_network_pct.toFixed(1)}%</div>
                  <div className="kpi-note">
                    {algoData.reachable_pairs} / {algoData.total_network_pairs} pairs
                  </div>
                </div>
              </div>
              <div className="muted" style={{ marginTop: 8 }}>
                Removed routers: {fad.removed_nodes.length ? fad.removed_nodes.map((r) => `R${r}`).join(", ") : "None"} •
                Removed by colour: {fad.removed_links_by_colour.length} links •
                Mean Prefix LFIB: {sim.state_summary.mean_prefix_lfib.toFixed(1)} • Mean SPF runs:{" "}
                {sim.state_summary.mean_spf_runs.toFixed(2)}
              </div>
            </div>

            <div className="card">
              <h3>
                Router R{srcRouter} LFIB Table ({srcLfib.length} Prefix Entries, {srcRouterInfo?.adj_lfib_entries ?? 0} Adj-SIDs,{" "}
                {srcRouterInfo?.spf_runs ?? 0} SPF runs)
              </h3>
              <div className="table-wrap" style={{ maxHeight: 240, overflowY: "auto" }}>
                <table>
                  <thead>
                    <tr>
                      <th>Algo</th>
                      <th>Dest</th>
                      <th>Prefix-SID</th>
                      <th>Next-Hop</th>
                      <th>Cost</th>
                      <th>Delay (ms)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {srcLfib.slice(0, 60).map((entry, idx) => (
                      <tr key={idx}>
                        <td className="mono">{entry.algo_id}</td>
                        <td className="mono">R{entry.dest_router}</td>
                        <td className="mono">{entry.prefix_sid}</td>
                        <td className="mono">R{entry.next_hop}</td>
                        <td className="mono">{entry.path_cost}</td>
                        <td className="mono">{entry.path_delay.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
