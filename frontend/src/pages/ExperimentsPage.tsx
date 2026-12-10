import React, { useEffect, useState } from "react";
import { apiClient } from "../api/client";
import { ErrorBarChart, type ChartSeries } from "../components/ErrorBarChart";
import { HeatmapChart } from "../components/HeatmapChart";
import type { DatasetDescriptor, RawDatasetResponse, SweepResponse } from "../types/api";

type SweepTab = "num_algos" | "strictness" | "support" | "heatmap" | "bonus";

const ALGO_STYLE: Record<number, { label: string; color: string; marker: ChartSeries["marker"] }> = {
  0: { label: "Algo 0 (Default IGP)", color: "#111827", marker: "square" },
  128: { label: "Algo 128 (Delay, Excl. Red)", color: "#0072b2", marker: "circle" },
  129: { label: "Algo 129 (IGP, Excl. Red)", color: "#d55e00", marker: "triangle" },
  130: { label: "Algo 130 (Delay, Excl. Blue)", color: "#009e73", marker: "diamond" },
  131: { label: "Algo 131 (IGP, Excl. Blue)", color: "#cc79a7", marker: "triangle" },
};

function buildAlgoSeries(
  rows: Array<Record<string, string | number>>,
  xCol: string,
  yColMean: string,
  yColCI: string,
  yColStd: string,
  algoIds: number[],
  xScale = 1
): ChartSeries[] {
  return algoIds
    .map((aid): ChartSeries | null => {
      const sub = rows
        .filter((r) => Number(r.algo_id) === aid)
        .sort((a, b) => Number(a[xCol]) - Number(b[xCol]));
      if (sub.length === 0) return null;
      const meta = ALGO_STYLE[aid] ?? { label: `Algo ${aid}`, color: "#4b5563", marker: "circle" as const };
      return {
        id: `algo-${aid}`,
        label: meta.label,
        color: meta.color,
        marker: meta.marker,
        points: sub.map((r) => ({
          x: Number(r[xCol]) * xScale,
          y: Number(r[yColMean]),
          ci95: Number(r[yColCI] ?? 0),
          std: Number(r[yColStd] ?? 0),
          nSeeds: Number(r.n_seeds ?? 15),
        })),
      };
    })
    .filter((s): s is ChartSeries => s !== null);
}

export const ExperimentsPage: React.FC<{ datasets: DatasetDescriptor[] }> = ({ datasets }) => {
  const [activeSweep, setActiveSweep] = useState<SweepTab>("strictness");
  const [sweepData, setSweepData] = useState<SweepResponse | null>(null);
  const [stateSweep, setStateSweep] = useState<SweepResponse | null>(null);
  const [bonusSeg, setBonusSeg] = useState<SweepResponse | null>(null);
  const [bonusFail, setBonusFail] = useState<SweepResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Raw CSV inspector state
  const [selectedRawKey, setSelectedRawKey] = useState<string>("raw_sweep_strictness");
  const [rawData, setRawData] = useState<RawDatasetResponse | null>(null);
  const [rawLoading, setRawLoading] = useState(false);
  const [rawError, setRawError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    if (activeSweep === "bonus") {
      Promise.all([apiClient.getSweep("bonus_segments"), apiClient.getSweep("bonus_failures")])
        .then(([seg, fail]) => {
          if (active) {
            setBonusSeg(seg);
            setBonusFail(fail);
          }
        })
        .catch((err: unknown) => {
          if (active) setError(err instanceof Error ? err.message : "Failed to load bonus sweeps");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else if (activeSweep === "num_algos") {
      Promise.all([apiClient.getSweep("num_algos"), apiClient.getSweep("router_state")])
        .then(([s1, st]) => {
          if (active) {
            setSweepData(s1);
            setStateSweep(st);
          }
        })
        .catch((err: unknown) => {
          if (active) setError(err instanceof Error ? err.message : "Failed to load #algos sweep");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else {
      apiClient
        .getSweep(activeSweep)
        .then((res) => {
          if (active) setSweepData(res);
        })
        .catch((err: unknown) => {
          if (active) setError(err instanceof Error ? err.message : "Failed to load sweep");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }

    return () => {
      active = false;
    };
  }, [activeSweep]);

  useEffect(() => {
    let active = true;
    setRawLoading(true);
    setRawError(null);
    apiClient
      .getRawDataset(selectedRawKey, 100, 0)
      .then((res) => {
        if (active) setRawData(res);
      })
      .catch((err: unknown) => {
        if (active) setRawError(err instanceof Error ? err.message : "Failed to load raw dataset");
      })
      .finally(() => {
        if (active) setRawLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedRawKey]);

  const sweepTabs: Array<{ id: SweepTab; label: string }> = [
    { id: "strictness", label: "Sweep: Exclusion Strictness" },
    { id: "support", label: "Sweep: Partial Deployment" },
    { id: "num_algos", label: "Sweep: #Flex-Algos & LFIB/SPF State" },
    { id: "heatmap", label: "2D Grid: Support × Exclusion" },
    { id: "bonus", label: "Bonus Studies (B1 & B2)" },
  ];

  return (
    <div>
      <div className="card">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 8, marginBottom: 12 }}>
          <div>
            <h2 style={{ marginBottom: 2 }}>Experiment Explorer (Independent One-Factor-at-a-Time Sweeps)</h2>
            <div className="muted">
              Each tab isolates one varied parameter while holding the other two parameters fixed at baseline.
            </div>
          </div>
          <span className="badge badge-saved">Saved CSVs • 95% Student-t CI (n=15 seeds)</span>
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {sweepTabs.map((t) => (
            <button
              key={t.id}
              className={`btn btn-pill ${activeSweep === t.id ? "active" : ""}`}
              onClick={() => setActiveSweep(t.id)}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {loading && <div className="card">Loading saved experiment curves...</div>}
      {error && (
        <div className="alert alert-danger">
          {error}. If <code>results/</code> is missing, run <code>python run_all.py</code>.
        </div>
      )}

      {!loading && !error && activeSweep === "strictness" && sweepData && (
        <div>
          <div className="alert alert-ok">
            <strong>{sweepData.title}</strong> — Fixed baseline: <span className="mono">{sweepData.fixed_baseline}</span> •{" "}
            {sweepData.seed_count_note} • Error bars: {sweepData.error_bar_method}
          </div>
          <div className="grid-2">
            <div className="card">
              <ErrorBarChart
                title="Delay Reduction (%) vs. Exclusion Strictness"
                xLabel="Excluded Links per Colour (%)"
                yLabel="Delay Reduction vs. Algo 0 (%)"
                zeroLine
                series={buildAlgoSeries(
                  sweepData.rows,
                  "excluded_pct",
                  "mean_delay_reduction_pct_mean",
                  "mean_delay_reduction_pct_ci95",
                  "mean_delay_reduction_pct_std",
                  [128, 129],
                  100
                )}
                caption="Mean ± 95% Student-t CI (n=15 seeds, df=14). Positive = faster than Algo 0; negative = exclusion detour inflation."
              />
            </div>
            <div className="card">
              <ErrorBarChart
                title="Participant Reachability (%) vs. Exclusion Strictness"
                xLabel="Excluded Links per Colour (%)"
                yLabel="Reachable Pairs (%)"
                yMinForce={40}
                yMaxForce={104}
                series={buildAlgoSeries(
                  sweepData.rows,
                  "excluded_pct",
                  "reachability_participants_pct_mean",
                  "reachability_participants_pct_ci95",
                  "reachability_participants_pct_std",
                  [0, 128, 129],
                  100
                )}
                caption="100% router support; loss below 100% reflects colour-exclusion topology partitioning."
              />
            </div>
          </div>
        </div>
      )}

      {!loading && !error && activeSweep === "support" && sweepData && (
        <div>
          <div className="alert alert-ok">
            <strong>{sweepData.title}</strong> — Fixed baseline: <span className="mono">{sweepData.fixed_baseline}</span> •{" "}
            {sweepData.seed_count_note} • Error bars: {sweepData.error_bar_method}
          </div>
          <div className="grid-2">
            <div className="card">
              <ErrorBarChart
                title="Participant Reachability [P(P-1)] vs. Router Support (%)"
                xLabel="Router Support (%)"
                yLabel="Participant Reachability (%)"
                yMinForce={0}
                yMaxForce={105}
                series={buildAlgoSeries(
                  sweepData.rows,
                  "support_pct",
                  "reachability_participants_pct_mean",
                  "reachability_participants_pct_ci95",
                  "reachability_participants_pct_std",
                  [0, 128, 129],
                  100
                )}
                caption="Pure partition effect among P participating routers. Unsupported transit routers sever backbone bridges."
              />
            </div>
            <div className="card">
              <ErrorBarChart
                title="Network-Wide Reachability [N(N-1)] vs. Router Support (%)"
                xLabel="Router Support (%)"
                yLabel="Network-Wide Reachability (%)"
                yMinForce={0}
                yMaxForce={105}
                series={buildAlgoSeries(
                  sweepData.rows,
                  "support_pct",
                  "reachability_network_pct_mean",
                  "reachability_network_pct_ci95",
                  "reachability_network_pct_std",
                  [0, 128, 129],
                  100
                )}
                caption="Combined deployment + partition effect across all N(N-1) = 380 ordered router pairs."
              />
            </div>
          </div>
        </div>
      )}

      {!loading && !error && activeSweep === "num_algos" && sweepData && stateSweep && (
        <div>
          <div className="alert alert-ok">
            <strong>{sweepData.title}</strong> — Fixed baseline: <span className="mono">{sweepData.fixed_baseline}</span> •{" "}
            {sweepData.seed_count_note} • Error bars: {sweepData.error_bar_method}
          </div>
          <div className="grid-2">
            <div className="card">
              <ErrorBarChart
                title="Per-Router LFIB Entries vs. Number of Flex-Algos"
                xLabel="Deployed Flex-Algos (#, Algo 0 always included)"
                yLabel="LFIB Entries per Router (count)"
                yMinForce={0}
                series={[
                  {
                    id: "pref-lfib",
                    label: "Prefix-SID LFIB (Primary)",
                    color: "#0072b2",
                    marker: "circle",
                    points: stateSweep.rows.map((r) => ({
                      x: Number(r.num_flex_algos),
                      y: Number(r.prefix_lfib_mean),
                      ci95: Number(r.prefix_lfib_ci95),
                      std: Number(r.prefix_lfib_std),
                      nSeeds: Number(r.n_seeds),
                    })),
                  },
                  {
                    id: "tot-lfib",
                    label: "Total LFIB (Prefix + Adj-SIDs)",
                    color: "#d55e00",
                    marker: "square",
                    points: stateSweep.rows.map((r) => ({
                      x: Number(r.num_flex_algos),
                      y: Number(r.total_lfib_mean),
                      ci95: Number(r.total_lfib_ci95),
                      std: Number(r.total_lfib_std),
                      nSeeds: Number(r.n_seeds),
                    })),
                  },
                ]}
                caption="Mean ± 95% Student-t CI across n=15 seeds. Marginal growth ~+17.51 prefix entries per added Flex-Algo."
              />
            </div>
            <div className="card">
              <ErrorBarChart
                title="Per-Router SPF Computations vs. Number of Flex-Algos"
                xLabel="Deployed Flex-Algos (#, Algo 0 always included)"
                yLabel="SPF Runs per Router (count)"
                yMinForce={0}
                series={[
                  {
                    id: "spf-runs",
                    label: "Measured SPF Executions (1 + #Flex-Algos)",
                    color: "#009e73",
                    marker: "diamond",
                    points: stateSweep.rows.map((r) => ({
                      x: Number(r.num_flex_algos),
                      y: Number(r.spf_runs_mean),
                      ci95: Number(r.spf_runs_ci95),
                      std: Number(r.spf_runs_std),
                      nSeeds: Number(r.n_seeds),
                    })),
                  },
                ]}
                caption="Exact linear control-plane CPU scaling: 1 SPF run per supported algorithm."
              />
            </div>
          </div>
        </div>
      )}

      {!loading && !error && activeSweep === "heatmap" && sweepData && (
        <div className="grid-2">
          <div className="card">
            <HeatmapChart
              title="Algo 128 Participant Reachability [P(P-1)]"
              cells={sweepData.rows
                .filter((r) => Number(r.algo_id) === 128)
                .map((r) => ({
                  supportPct: Number(r.support_pct),
                  excludedPct: Number(r.excluded_pct),
                  value: Number(r.reachability_participants_pct_mean),
                  ci95: Number(r.reachability_participants_pct_ci95),
                }))}
              caption="Hover any cell for mean ± 95% CI (n=15 seeds). Safe zone (>=90%) requires >=85% support and <=15% excluded."
            />
          </div>
          <div className="card">
            <HeatmapChart
              title="Algo 128 Network-Wide Reachability [N(N-1)]"
              cells={sweepData.rows
                .filter((r) => Number(r.algo_id) === 128)
                .map((r) => ({
                  supportPct: Number(r.support_pct),
                  excludedPct: Number(r.excluded_pct),
                  value: Number(r.reachability_network_pct_mean),
                  ci95: Number(r.reachability_network_pct_ci95),
                }))}
              caption="Includes non-participating pairs in denominator N(N-1)=380."
            />
          </div>
        </div>
      )}

      {!loading && !error && activeSweep === "bonus" && bonusSeg && bonusFail && (
        <div className="grid-2">
          <div className="card">
            <ErrorBarChart
              title="Bonus B1: Mean SIDs Saved vs. Strict Algo-0 Stack"
              xLabel="Excluded Links per Colour (%)"
              yLabel="Mean SIDs Saved per Path (count)"
              zeroLine
              series={buildAlgoSeries(
                bonusSeg.rows,
                "excluded_pct",
                "mean_sids_saved_mean",
                "mean_sids_saved_ci95",
                "mean_sids_saved_std",
                [128, 129],
                100
              )}
              caption="SIDs saved = Algo-0 strict segment list length - 1 Flex-Algo SID (n=15 seeds, 95% CI)."
            />
          </div>
          <div className="card">
            <ErrorBarChart
              title="Bonus B2: Single-Link Failure Reachability Loss"
              xLabel="Router Support (%)"
              yLabel="Mean Participant Reachability Loss (pp)"
              yMinForce={0}
              series={buildAlgoSeries(
                bonusFail.rows,
                "support_pct",
                "mean_loss_part_mean",
                "mean_loss_part_ci95",
                "mean_loss_part_std",
                [0, 128, 129],
                100
              )}
              caption="Exhaustive single-link failure across all |E| links (n=15 seeds, 95% CI)."
            />
          </div>
        </div>
      )}

      {/* Raw Per-Seed Inspector & CSV Download */}
      <div className="card">
        <div className="controls-row" style={{ justifyContent: "space-between", marginBottom: 12 }}>
          <div>
            <h3 style={{ marginBottom: 2 }}>Raw Per-Seed Data Inspector &amp; CSV Export</h3>
            <div className="muted">Inspect exact per-run rows from <code>results/*.csv</code> or download any dataset.</div>
          </div>
          <div className="controls-row">
            <div className="field">
              <label htmlFor="raw-ds">Select Saved CSV Dataset</label>
              <select
                id="raw-ds"
                value={selectedRawKey}
                onChange={(e) => setSelectedRawKey(e.target.value)}
              >
                {datasets.map((ds) => (
                  <option key={ds.key} value={ds.key} disabled={!ds.available}>
                    {ds.filename} ({ds.row_count} rows)
                  </option>
                ))}
              </select>
            </div>
            <a
              className="btn btn-primary"
              href={`/api/experiments/download/${encodeURIComponent(selectedRawKey)}`}
              download
            >
              Download CSV
            </a>
          </div>
        </div>

        {rawLoading && <div className="muted">Loading CSV rows...</div>}
        {rawError && <div className="alert alert-danger">{rawError}</div>}
        {rawData && !rawLoading && (
          <div>
            <div className="muted" style={{ marginBottom: 6 }}>
              Showing {rawData.rows.length} of {rawData.total_rows} rows from <span className="mono">{rawData.filename}</span>
            </div>
            <div className="table-wrap" style={{ maxHeight: 300, overflowY: "auto" }}>
              <table>
                <thead>
                  <tr>
                    {rawData.columns.map((c) => (
                      <th key={c}>{c}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rawData.rows.map((row, idx) => (
                    <tr key={idx}>
                      {rawData.columns.map((c) => (
                        <td key={c} className="mono">
                          {typeof row[c] === "number"
                            ? Number.isInteger(row[c])
                              ? row[c]
                              : Number(row[c]).toFixed(3)
                            : String(row[c] ?? "")}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
