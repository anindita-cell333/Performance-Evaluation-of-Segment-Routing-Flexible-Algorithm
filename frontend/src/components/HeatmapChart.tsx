import React, { useState } from "react";

interface HeatmapCell {
  supportPct: number;
  excludedPct: number;
  value: number;
  ci95: number;
}

interface HeatmapChartProps {
  title: string;
  cells: HeatmapCell[];
  caption: string;
}

function heatColor(pct: number): string {
  // Accessible perceptual ramp from deep navy -> teal -> yellow-green
  const t = Math.max(0, Math.min(1, pct / 100));
  const r = Math.round(32 + t * 185);
  const g = Math.round(52 + Math.sin(t * Math.PI * 0.75) * 145 + t * 40);
  const b = Math.round(115 - t * 65);
  return `rgb(${r}, ${Math.min(240, g)}, ${b})`;
}

export const HeatmapChart: React.FC<HeatmapChartProps> = ({ title, cells, caption }) => {
  const [hover, setHover] = useState<HeatmapCell | null>(null);
  const supports = Array.from(new Set(cells.map((c) => c.supportPct))).sort((a, b) => b - a);
  const excls = Array.from(new Set(cells.map((c) => c.excludedPct))).sort((a, b) => a - b);

  const cellMap = new Map(cells.map((c) => [`${c.supportPct}_${c.excludedPct}`, c]));

  return (
    <div>
      <div style={{ fontWeight: 700, fontSize: 13.5, color: "#0b2545", marginBottom: 6 }}>
        {title}
      </div>
      <div className="table-wrap">
        <table style={{ textAlign: "center" }}>
          <thead>
            <tr>
              <th>Support \ Excluded</th>
              {excls.map((ex) => (
                <th key={ex} style={{ textAlign: "center" }}>
                  {Math.round(ex * 100)}% Excl.
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {supports.map((sup) => (
              <tr key={sup}>
                <th>{Math.round(sup * 100)}% Support</th>
                {excls.map((ex) => {
                  const c = cellMap.get(`${sup}_${ex}`);
                  if (!c) return <td key={ex}>—</td>;
                  const darkText = c.value >= 55;
                  return (
                    <td
                      key={ex}
                      onMouseEnter={() => setHover(c)}
                      onMouseLeave={() => setHover(null)}
                      style={{
                        background: heatColor(c.value),
                        color: darkText ? "#111827" : "#ffffff",
                        fontWeight: 700,
                        textAlign: "center",
                        cursor: "default",
                      }}
                    >
                      {c.value.toFixed(1)}%
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="chart-caption">
        {hover
          ? `Cell (${Math.round(hover.supportPct * 100)}% support, ${Math.round(hover.excludedPct * 100)}% excluded): ${hover.value.toFixed(2)}% ± ${hover.ci95.toFixed(2)}% (95% Student-t CI, n=15 seeds)`
          : caption}
      </div>
    </div>
  );
};
