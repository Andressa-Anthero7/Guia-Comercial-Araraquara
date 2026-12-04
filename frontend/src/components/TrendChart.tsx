import { useEffect, useState } from "react";
import "./TrendChart.css";

export interface TrendPoint { day: string; value: number }

const date = (value: string) => new Date(`${value}T12:00:00`).toLocaleDateString("pt-BR");
const shortDate = (value: string) => new Date(`${value}T12:00:00`).toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
const integer = (value: number) => value.toLocaleString("pt-BR");

export function TrendChart({ points, color, title }: { points: TrendPoint[]; color: string; title: string }) {
  const [mobile, setMobile] = useState(() => typeof window !== "undefined" && window.matchMedia("(max-width: 760px)").matches);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 760px)");
    const update = () => setMobile(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  const width = mobile ? 620 : 720, height = mobile ? 400 : 170;
  const plot = mobile ? { left: 48, right: 18, top: 27, bottom: 52 } : { left: 50, right: 15, top: 12, bottom: 28 };
  const plotWidth = width - plot.left - plot.right;
  const plotHeight = height - plot.top - plot.bottom;
  const maximum = Math.max(1, ...points.map(point => point.value));
  const ceiling = maximum <= 5 ? 5 : Math.ceil(maximum / 5) * 5;
  const coords = points.map((point, index) => ({
    ...point,
    x: plot.left + (points.length <= 1 ? plotWidth / 2 : (index / (points.length - 1)) * plotWidth),
    y: plot.top + plotHeight - (point.value / ceiling) * plotHeight,
  }));
  const line = coords.map(point => `${point.x},${point.y}`).join(" ");
  const area = coords.length ? `${plot.left},${plot.top + plotHeight} ${line} ${plot.left + plotWidth},${plot.top + plotHeight}` : "";
  const labelStep = Math.max(1, Math.ceil(points.length / 7));
  const ticks = coords.filter((_, index) => index % labelStep === 0 || index === coords.length - 1);

  return <div className="analytics-chart-wrap">
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title} ao longo do período`} className="analytics-chart-svg">
      <defs><linearGradient id="analytics-chart-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity=".24" /><stop offset="100%" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      {[0, 1, 2, 3, 4].map(tick => {
        const y = plot.top + plotHeight - (tick / 4) * plotHeight;
        return <g key={tick}><line x1={plot.left} x2={width - plot.right} y1={y} y2={y} className="analytics-chart-grid" /><text x={plot.left - 13} y={y + 4} textAnchor="end" className="analytics-chart-axis">{integer(Math.round((ceiling * tick) / 4))}</text></g>;
      })}
      {area && <polygon points={area} fill="url(#analytics-chart-fill)" />}
      {coords.length > 1 && <polyline points={line} fill="none" stroke={color} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />}
      {coords.length === 1 && <circle cx={coords[0].x} cy={coords[0].y} r="5" fill={color} />}
      {ticks.map(point => <g key={point.day}><circle cx={point.x} cy={point.y} r="5" fill="white" stroke={color} strokeWidth="2.5"><title>{date(point.day)}: {integer(point.value)} {title.toLocaleLowerCase("pt-BR")}</title></circle><text x={point.x} y={height - 10} textAnchor="middle" className="analytics-chart-axis">{shortDate(point.day)}</text></g>)}
      {!points.some(point => point.value) && <text x={width / 2} y={height / 2} textAnchor="middle" className="analytics-chart-empty">Sem eventos neste período</text>}
    </svg>
  </div>;
}
