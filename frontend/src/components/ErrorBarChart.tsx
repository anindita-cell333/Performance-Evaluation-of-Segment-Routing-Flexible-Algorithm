import React, { useState } from "react";

export interface ChartSeries {
  id: string;
  label: string;
  color: string;
  marker: "circle" | "triangle" | "square" | "diamond";
  points: Array<{
    x: number;
    y: number;
    ci95?: number;
    std?: number;
    nSeeds?: number;
  }>;
}

interface ErrorBarChartProps {
  title: string;
  xLabel: string;
  yLabel: string;
  series: ChartSeries[];
  caption: string;
  xTickLabels?: Record<number, string>;
  zeroLine?: boolean;
  yMinForce?: number;
  yMaxForce?: number;
}

function renderMarker(
  marker: ChartSeries["marker"],
  cx: number,
  cy: number,
  color: string
) {
  switch (marker) {
    case "circle":
      return <circle cx={cx} cy={cy} r={4.5} fill={color} stroke="#fff" strokeWidth={1.2} />;
    case "square":
      return (
        <rect x={cx - 4} y={cy - 4} width={8} height={8} fill={color} stroke="#fff" strokeWidth={1.2} />
      );
    case "triangle":
      return (
        <polygon
          points={`${cx},${cy - 5} ${cx + 5},${cy + 4} ${cx - 5},${cy + 4}`}
          fill={color}
          stroke="#fff"
          strokeWidth={1.1}
        />
      );
    case "diamond":
      return (
        <polygon
          points={`${cx},${cy - 5.5} ${cx + 5.5},${cy} ${cx},${cy + 5.5} ${cx - 5.5},${cy}`}
          fill={color}
          stroke="#fff"
          strokeWidth={1.1}
        />
      );
  }
}

export const ErrorBarChart: React.FC<ErrorBarChartProps> = ({
  title,
  xLabel,
  yLabel,
  series,
  caption,
  xTickLabels,
  zeroLine = false,
  yMinForce,
  yMaxForce,
}) => {
  const [hoverInfo, setHoverInfo] = useState<{
    xPx: number;
    yPx: number;
    text: string;
  } | null>(null);

  const W = 560;
  const H = 300;
  const M = { top: 26, right: 20, bottom: 48, left: 60 };
  const pw = W - M.left - M.right;
  const ph = H - M.top - M.bottom;

  const allPts = series.flatMap((s) => s.points);
  if (allPts.length === 0) {
    return (
      <div className="alert alert-warn">No data points available for {title}.</div>
    );
  }

  const xs = Array.from(new Set(allPts.map((p) => p.x))).sort((a, b) => a - b);
  const xMin = xs[0];
  const xMax = xs[xs.length - 1];
  const xSpan = xMax - xMin || 1;

  let yMin = Math.min(...allPts.map((p) => p.y - (p.ci95 ?? 0)));
  let yMax = Math.max(...allPts.map((p) => p.y + (p.ci95 ?? 0)));
  if (zeroLine) {
    yMin = Math.min(yMin, 0);
    yMax = Math.max(yMax, 0);
  }
  const pad = (yMax - yMin || 1) * 0.12;
  yMin = yMinForce !== undefined ? yMinForce : yMin - pad;
  yMax = yMaxForce !== undefined ? yMaxForce : yMax + pad;
  const ySpan = yMax - yMin || 1;

  const sx = (x: number) => M.left + ((x - xMin) / xSpan) * pw;
  const sy = (y: number) => M.top + ph - ((y - yMin) / ySpan) * ph;

  const yTicks = Array.from({ length: 5 }, (_, i) => yMin + (i / 4) * ySpan);

  return (
    <div style={{ position: "relative" }}>
      <div style={{ fontWeight: 700, fontSize: 13.5, color: "#0b2545", marginBottom: 4 }}>
        {title}
      </div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        style={{ width: "100%", height: "auto", background: "#fff", border: "1px solid #e2e8f0", borderRadius: 6 }}
        role="img"
        aria-label={title}
      >
        {/* Y grid & ticks */}
        {yTicks.map((yt, idx) => {
          const py = sy(yt);
          return (
            <g key={idx}>
              <line x1={M.left} y1={py} x2={W - M.right} y2={py} stroke="#e2e8f0" strokeDasharray="3,3" />
              <text x={M.left - 8} y={py} textAnchor="end" dominantBaseline="central" fontSize="10" fill="#4b5563">
                {yt.toFixed(Math.abs(yt) >= 100 ? 0 : 1)}
              </text>
            </g>
          );
        })}

        {/* Zero line */}
        {zeroLine && yMin <= 0 && yMax >= 0 && (
          <line
            x1={M.left}
            y1={sy(0)}
            x2={W - M.right}
            y2={sy(0)}
            stroke="#64748b"
            strokeWidth={1.1}
            strokeDasharray="5,3"
          />
        )}

        {/* Axes */}
        <line x1={M.left} y1={M.top} x2={M.left} y2={H - M.bottom} stroke="#334155" strokeWidth={1.2} />
        <line x1={M.left} y1={H - M.bottom} x2={W - M.right} y2={H - M.bottom} stroke="#334155" strokeWidth={1.2} />

        {/* X ticks */}
        {xs.map((xv) => {
          const px = sx(xv);
          const lbl = xTickLabels?.[xv] ?? String(xv);
          return (
            <g key={xv}>
              <line x1={px} y1={H - M.bottom} x2={px} y2={H - M.bottom + 4} stroke="#334155" />
              <text x={px} y={H - M.bottom + 15} textAnchor="middle" fontSize="10" fill="#4b5563">
                {lbl}
              </text>
            </g>
          );
        })}

        {/* Axis labels */}
        <text x={M.left + pw / 2} y={H - 8} textAnchor="middle" fontSize="11" fontWeight="600" fill="#1e293b">
          {xLabel}
        </text>
        <text
          x={15}
          y={M.top + ph / 2}
          textAnchor="middle"
          fontSize="11"
          fontWeight="600"
          fill="#1e293b"
          transform={`rotate(-90, 15, ${M.top + ph / 2})`}
        >
          {yLabel}
        </text>

        {/* Series lines + error bars + markers */}
        {series.map((s) => {
          const sortedPts = [...s.points].sort((a, b) => a.x - b.x);
          const pathD = sortedPts
            .map((p, i) => `${i === 0 ? "M" : "L"} ${sx(p.x).toFixed(1)} ${sy(p.y).toFixed(1)}`)
            .join(" ");
          return (
            <g key={s.id}>
              <path d={pathD} fill="none" stroke={s.color} strokeWidth={2.1} />
              {sortedPts.map((p) => {
                const cx = sx(p.x);
                const cy = sy(p.y);
                const ci = p.ci95 ?? 0;
                const yHi = sy(p.y + ci);
                const yLo = sy(p.y - ci);
                const tip = `${s.label} @ ${xTickLabels?.[p.x] ?? p.x}: ${p.y.toFixed(2)} ± ${ci.toFixed(2)} (std=${(p.std ?? 0).toFixed(2)}, n=${p.nSeeds ?? 15})`;
                return (
                  <g
                    key={`${s.id}-${p.x}`}
                    style={{ cursor: "pointer" }}
                    onMouseEnter={() => setHoverInfo({ xPx: cx, yPx: cy, text: tip })}
                    onMouseLeave={() => setHoverInfo(null)}
                  >
                    {ci > 0 && (
                      <g stroke={s.color} strokeWidth={1.3} opacity={0.85}>
                        <line x1={cx} y1={yHi} x2={cx} y2={yLo} />
                        <line x1={cx - 4} y1={yHi} x2={cx + 4} y2={yHi} />
                        <line x1={cx - 4} y1={yLo} x2={cx + 4} y2={yLo} />
                      </g>
                    )}
                    {renderMarker(s.marker, cx, cy, s.color)}
                  </g>
                );
              })}
            </g>
          );
        })}

        {hoverInfo && (
          <g transform={`translate(${Math.min(Math.max(hoverInfo.xPx - 120, 12), W - 260)}, ${Math.max(hoverInfo.yPx - 36, 8)})`}>
            <rect width={250} height={24} rx={4} fill="rgba(15, 23, 42, 0.92)" />
            <text x={8} y={15} fontSize="10" fill="#ffffff">
              {hoverInfo.text}
            </text>
          </g>
        )}
      </svg>

      {/* Legend */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 6, fontSize: 12 }}>
        {series.map((s) => (
          <span key={s.id} style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
            <span
              style={{
                width: 10,
                height: 10,
                borderRadius: s.marker === "circle" ? "50%" : 2,
                background: s.color,
                display: "inline-block",
              }}
            />
            {s.label}
          </span>
        ))}
      </div>
      <div className="chart-caption">{caption}</div>
    </div>
  );
};
