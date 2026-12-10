import React from "react";
import type { FadStatus, LinkInfo, RouterInfo } from "../types/api";

interface TopologyCanvasProps {
  routers: RouterInfo[];
  links: LinkInfo[];
  fad: FadStatus;
  selectedAlgoId: number;
  srcRouter: number;
  dstRouter: number;
  primaryPath: number[] | null;
  algo0Path: number[] | null;
  compareAlgo0: boolean;
  showEdgeLabels: boolean;
  onSelectRouter: (routerId: number) => void;
}

function edgeKey(u: number, v: number): string {
  return u < v ? `${u}-${v}` : `${v}-${u}`;
}

function pathEdges(path: number[] | null): Set<string> {
  const s = new Set<string>();
  if (!path || path.length < 2) return s;
  for (let i = 0; i < path.length - 1; i++) {
    s.add(edgeKey(path[i], path[i + 1]));
  }
  return s;
}

export const TopologyCanvas: React.FC<TopologyCanvasProps> = ({
  routers,
  links,
  fad,
  selectedAlgoId,
  srcRouter,
  dstRouter,
  primaryPath,
  algo0Path,
  compareAlgo0,
  showEdgeLabels,
  onSelectRouter,
}) => {
  const W = 680;
  const H = 450;
  const PAD = 48;

  const participantSet = new Set(fad.participants);
  const excludedColorSet = new Set(fad.exclude_colors);
  const pEdges = pathEdges(primaryPath);
  const a0Edges = compareAlgo0 && selectedAlgoId !== 0 ? pathEdges(algo0Path) : new Set<string>();

  const pos = (r: RouterInfo) => ({
    cx: PAD + r.x * (W - 2 * PAD),
    cy: H - PAD - r.y * (H - 2 * PAD),
  });

  const routerMap = new Map(routers.map((r) => [r.id, r]));

  return (
    <div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        style={{
          width: "100%",
          height: "auto",
          background: "#fbfcfe",
          border: "1px solid #d8e0e8",
          borderRadius: 6,
          display: "block",
        }}
        role="img"
        aria-label={`Interactive SR-MPLS network topology for Algorithm ${selectedAlgoId}`}
      >
        {/* Base physical links */}
        {links.map((link) => {
          const ru = routerMap.get(link.u);
          const rv = routerMap.get(link.v);
          if (!ru || !rv) return null;
          const pu = pos(ru);
          const pv = pos(rv);
          const ek = edgeKey(link.u, link.v);

          const isPrunedByColor = excludedColorSet.has(link.colour);
          const isPrunedBySupport = !participantSet.has(link.u) || !participantSet.has(link.v);
          const isPruned = isPrunedByColor || isPrunedBySupport;

          let stroke = "#94a3b8";
          let dash: string | undefined = undefined;
          if (link.colour === "red") {
            stroke = "#d55e00";
            dash = "7,4";
          } else if (link.colour === "blue") {
            stroke = "#0072b2";
            dash = "2,4";
          }

          const mx = (pu.cx + pv.cx) / 2;
          const my = (pu.cy + pv.cy) / 2;

          return (
            <g key={`base-${ek}`} opacity={isPruned ? 0.28 : 0.85}>
              <line
                x1={pu.cx}
                y1={pu.cy}
                x2={pv.cx}
                y2={pv.cy}
                stroke={stroke}
                strokeWidth={link.colour === "none" ? 1.4 : 2.0}
                strokeDasharray={dash}
              />
              {isPrunedByColor && (
                <text
                  x={mx}
                  y={my}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fontSize="11"
                  fontWeight="700"
                  fill="#991b1b"
                >
                  ✕
                </text>
              )}
              {showEdgeLabels && !isPruned && (
                <g>
                  <rect
                    x={mx - 24}
                    y={my - 8}
                    width={48}
                    height={15}
                    rx={3}
                    fill="rgba(255,255,255,0.88)"
                    stroke="#e2e8f0"
                    strokeWidth={0.6}
                  />
                  <text
                    x={mx}
                    y={my + 0.5}
                    textAnchor="middle"
                    dominantBaseline="central"
                    fontSize="8.5"
                    fill="#334155"
                    fontFamily="monospace"
                  >
                    {link.igp_cost}/{link.delay.toFixed(1)}
                  </text>
                </g>
              )}
            </g>
          );
        })}

        {/* Algo 0 comparison path overlay */}
        {compareAlgo0 &&
          selectedAlgoId !== 0 &&
          links.map((link) => {
            const ek = edgeKey(link.u, link.v);
            if (!a0Edges.has(ek)) return null;
            const ru = routerMap.get(link.u)!;
            const rv = routerMap.get(link.v)!;
            const pu = pos(ru);
            const pv = pos(rv);
            return (
              <line
                key={`a0-${ek}`}
                x1={pu.cx}
                y1={pu.cy}
                x2={pv.cx}
                y2={pv.cy}
                stroke="#e69f00"
                strokeWidth={6}
                strokeDasharray="9,4"
                strokeLinecap="round"
                opacity={0.78}
              />
            );
          })}

        {/* Selected algorithm active path */}
        {links.map((link) => {
          const ek = edgeKey(link.u, link.v);
          if (!pEdges.has(ek)) return null;
          const ru = routerMap.get(link.u)!;
          const rv = routerMap.get(link.v)!;
          const pu = pos(ru);
          const pv = pos(rv);
          return (
            <line
              key={`pri-${ek}`}
              x1={pu.cx}
              y1={pu.cy}
              x2={pv.cx}
              y2={pv.cy}
              stroke="#009e73"
              strokeWidth={4}
              strokeLinecap="round"
            />
          );
        })}

        {/* Router nodes */}
        {routers.map((r) => {
          const { cx, cy } = pos(r);
          const isSupported = participantSet.has(r.id);
          const isSrc = r.id === srcRouter;
          const isDst = r.id === dstRouter;
          const onPrimary = primaryPath ? primaryPath.includes(r.id) : false;

          let fill = isSupported ? "#0072b2" : "#e5e7eb";
          let stroke = isSupported ? "#ffffff" : "#4b5563";
          if (isSrc) stroke = "#009e73";
          if (isDst) stroke = "#d55e00";

          return (
            <g
              key={r.id}
              style={{ cursor: "pointer" }}
              onClick={() => onSelectRouter(r.id)}
            >
              <title>
                {`Router R${r.id} | ${isSupported ? `Supports Algo ${selectedAlgoId}` : `Unsupported in Algo ${selectedAlgoId}`} | SIDs: ${JSON.stringify(r.sids)}`}
              </title>

              {(isSrc || isDst || onPrimary) && (
                <circle
                  cx={cx}
                  cy={cy}
                  r={18}
                  fill="none"
                  stroke={isSrc ? "#009e73" : isDst ? "#d55e00" : "#009e73"}
                  strokeWidth={isSrc || isDst ? 2.5 : 1.5}
                  strokeDasharray={isSrc || isDst ? undefined : "3,2"}
                />
              )}

              {isSupported ? (
                <circle
                  cx={cx}
                  cy={cy}
                  r={13.5}
                  fill={fill}
                  stroke={stroke}
                  strokeWidth={2}
                />
              ) : (
                <polygon
                  points={`${cx},${cy - 14} ${cx + 14},${cy} ${cx},${cy + 14} ${cx - 14},${cy}`}
                  fill={fill}
                  stroke={stroke}
                  strokeWidth={1.8}
                  strokeDasharray="3,2"
                />
              )}

              <text
                x={cx}
                y={cy + 0.5}
                textAnchor="middle"
                dominantBaseline="central"
                fontSize="10.5"
                fontWeight="700"
                fill={isSupported ? "#ffffff" : "#1f2937"}
              >
                {r.id}
              </text>

              {isSrc && (
                <text x={cx} y={cy - 22} textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#065f46">
                  SRC
                </text>
              )}
              {isDst && (
                <text x={cx} y={cy - 22} textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#9a3412">
                  DST
                </text>
              )}
              {!isSupported && (
                <text x={cx} y={cy + 22} textAnchor="middle" fontSize="8.5" fontWeight="700" fill="#4b5563">
                  UNSUP
                </text>
              )}
            </g>
          );
        })}
      </svg>

      {/* Accessible shape + pattern + colour legend */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: "12px 18px",
          marginTop: 10,
          padding: "8px 12px",
          background: "#f8fafc",
          border: "1px solid #e2e8f0",
          borderRadius: 6,
          fontSize: 12,
        }}
      >
        <span>
          <strong style={{ color: "#0072b2" }}>● Circle</strong>: Supported Router
        </span>
        <span>
          <strong style={{ color: "#4b5563" }}>◇ Dashed Diamond (UNSUP)</strong>: Unsupported Router
        </span>
        <span>
          <strong style={{ color: "#64748b" }}>――</strong> Uncoloured Link
        </span>
        <span>
          <strong style={{ color: "#d55e00" }}>- - -</strong> Red Link {excludedColorSet.has("red") ? "(✕ Pruned)" : ""}
        </span>
        <span>
          <strong style={{ color: "#0072b2" }}>· · ·</strong> Blue Link {excludedColorSet.has("blue") ? "(✕ Pruned)" : ""}
        </span>
        <span>
          <strong style={{ color: "#009e73" }}>━━</strong> Algo {selectedAlgoId} Path
        </span>
        {compareAlgo0 && selectedAlgoId !== 0 && (
          <span>
            <strong style={{ color: "#e69f00" }}>▬ ▬</strong> Algo 0 Baseline Path
          </span>
        )}
      </div>
    </div>
  );
};
