import { useEffect, useMemo, useRef, useState } from "react";
import styles from "./HourlyChart.module.css";

interface HourlyPoint {
  hour: number;
  value: number;
  views: number;
  interactions: number;
  whatsapp: number;
  details?: string;
}

interface HourlyChartProps {
  points: HourlyPoint[];
  color: string;
  title: string;
  currentHour: number | null;
  scaleMode: "unit" | "auto";
  onScaleModeChange: (mode: "unit" | "auto") => void;
}

const integer = (value: number) => value.toLocaleString("pt-BR");
const niceStep = (value: number) => {
  const magnitude = 10 ** Math.floor(Math.log10(Math.max(1, value)));
  const normalized = value / magnitude;
  return (normalized <= 1 ? 1 : normalized <= 2 ? 2 : normalized <= 5 ? 5 : 10) * magnitude;
};
export function HourlyChart({ points, color, title, currentHour, scaleMode, onScaleModeChange }: HourlyChartProps) {
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const [pinnedIndex, setPinnedIndex] = useState<number | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);

  useEffect(() => {
    const updateWidth = () => {
      if (containerRef.current) {
        setWidth(containerRef.current.clientWidth);
      }
    };
    updateWidth();
    window.addEventListener("resize", updateWidth);
    return () => window.removeEventListener("resize", updateWidth);
  }, []);

  const plotWidth = width - 60;
  const plotHeight = 140;
  const plotLeft = 50;
  const plotTop = 20;
  const plotRight = 10;
  const plotBottom = 34;

  const maximum = Math.max(0, ...points.map((point) => point.value));
  const labelEvery = niceStep(maximum / 12);
  const minorStep = Math.max(1, Math.ceil(labelEvery / 25));
  const autoStep = niceStep(maximum / 4);
  const ceiling = scaleMode === "unit"
    ? Math.max(minorStep, Math.ceil(maximum / minorStep) * minorStep)
    : Math.max(autoStep * 4, Math.ceil(maximum / autoStep) * autoStep);
  const yTicks = scaleMode === "unit"
    ? Array.from({ length: Math.floor(ceiling / minorStep) + 1 }, (_, index) => index * minorStep)
    : [0, 1, 2, 3, 4].map((index) => ceiling * index / 4);

  const coords = useMemo(
    () =>
      points.map((point, index) => ({
        ...point,
        x: plotLeft + (index / 23) * plotWidth,
        y: plotTop + plotHeight - (point.value / ceiling) * plotHeight,
      })),
    [points, plotWidth, plotHeight, ceiling]
  );

  const line = coords.map((p) => p.x + "," + p.y).join(" ");
  const area = coords.length
    ? plotLeft + "," + (plotTop + plotHeight) + " " + line + " " + (plotLeft + plotWidth) + "," + (plotTop + plotHeight)
    : "";

  const activeIndex = pinnedIndex ?? hoveredIndex;
  const active = activeIndex != null ? coords[activeIndex] : null;

  const tooltipX = active ? Math.min(width - 260, Math.max(10, active.x + 10)) : 0;
  const tooltipY = active ? Math.max(10, Math.min(260, active.y - 140)) : 0;

  return (
      <div className={styles.hourlyChartWrap} ref={containerRef}>
      <div className="analytics-chart-scale-row">
        <span>{scaleMode === "unit" ? `Marcas de ${integer(minorStep)} em ${integer(minorStep)} · rótulos a cada ${integer(labelEvery)}` : `Eixo vertical · intervalos de ${integer(autoStep)}`}</span>
        <div className="analytics-chart-scale" role="group" aria-label="Escala do eixo vertical">
          <button type="button" aria-pressed={scaleMode === "unit"} className={scaleMode === "unit" ? "active" : ""} onClick={() => onScaleModeChange("unit")}>1 em 1</button>
          <button type="button" aria-pressed={scaleMode === "auto"} className={scaleMode === "auto" ? "active" : ""} onClick={() => onScaleModeChange("auto")}>Automática</button>
        </div>
      </div>
      <svg viewBox={"0 0 " + width + " " + (plotHeight + plotTop + plotBottom)} role="img" aria-label={title + " hora a hora"} className={styles.hourlyChartSvg}>
        <defs>
          <linearGradient id="hourly-chart-fill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity=".24" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        {yTicks.map((value) => {
          const y = plotTop + plotHeight - (value / ceiling) * plotHeight;
          const showLabel = scaleMode === "auto" || value % labelEvery === 0 || value === ceiling;
          return (
            <g key={value}>
              <line x1={showLabel ? plotLeft : plotLeft - 5} x2={showLabel ? plotLeft + plotWidth : plotLeft} y1={y} y2={y} className={`${styles.hourlyChartGrid} ${showLabel ? "" : "analytics-chart-grid-minor"}`} />
              {showLabel && <text x={plotLeft - 10} y={y + 4} textAnchor="end" className={styles.hourlyChartAxis}>{integer(value)}</text>}
            </g>
          );
        })}
        {currentHour !== null && (
          <line
            x1={plotLeft + (currentHour / 23) * plotWidth}
            x2={plotLeft + (currentHour / 23) * plotWidth}
            y1={plotTop}
            y2={plotTop + plotHeight}
            stroke="#f59e0b"
            strokeDasharray="4 4"
            strokeWidth="1.5"
            opacity="0.6"
          />
        )}
        {area && <polygon points={area} fill="url(#hourly-chart-fill)" />}
        {coords.length > 1 && (
          <polyline points={line} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
        )}
        {coords.map((point, index) => (
          <g
            key={point.hour}
            className={styles.hourlyChartPoint}
            tabIndex={0}
            role="button"
            aria-label={String(point.hour).padStart(2, "0") + "h: " + integer(point.value) + " " + title.toLowerCase() + ". " + (point.details ?? integer(point.views) + " visualizações, " + integer(point.interactions) + " interações, " + integer(point.whatsapp) + " WhatsApp.")}
            onMouseEnter={() => setHoveredIndex(index)}
            onMouseLeave={() => {
              if (pinnedIndex == null) setHoveredIndex(null);
            }}
            onFocus={() => setHoveredIndex(index)}
            onBlur={() => {
              if (pinnedIndex == null) setHoveredIndex(null);
            }}
            onClick={() => setPinnedIndex((current) => (current === index ? null : index))}
            onKeyDown={(event) => {
              if (event.key === "Enter" || event.key === " ") {
                event.preventDefault();
                setPinnedIndex((current) => (current === index ? null : index));
              }
              if (event.key === "Escape") setPinnedIndex(null);
            }}
          >
            <circle cx={point.x} cy={point.y} r="14" fill="transparent" className={styles.hourlyChartHit} />
            <circle
              cx={point.x}
              cy={point.y}
              r={activeIndex === index ? 3.25 : 1.75}
              fill="white"
              stroke={color}
              strokeWidth="1.1"
              className={styles.hourlyChartDot}
            />
            <title>
              {String(point.hour).padStart(2, "0")}h: {integer(point.value)} {title.toLowerCase()}
            </title>
          </g>
        ))}
        {active && (
          <g className={styles.hourlyChartTooltip} pointerEvents="none">
            <line x1={active.x} x2={active.x} y1={plotTop} y2={plotTop + plotHeight} stroke={color} strokeDasharray="4 5" strokeOpacity=".45" />
            <circle cx={active.x} cy={active.y} r="8" fill="white" stroke={color} strokeWidth="3" />
            <rect x={tooltipX} y={tooltipY} width="250" height="120" rx="10" fill="white" stroke="#e5e7eb" strokeWidth="1" filter="drop-shadow(0 4px 6px rgba(0,0,0,0.1))" className={styles.hourlyChartTooltipRect} />
            <text x={tooltipX + 14} y={tooltipY + 28} className={styles.hourlyChartTooltipDate} fontWeight="600" fontSize="13">
              {String(active.hour).padStart(2, "0")}h00
            </text>
            <text x={tooltipX + 14} y={tooltipY + 56} className={styles.hourlyChartTooltipValue} fontWeight="700" fontSize="16" fill={color}>
              {integer(active.value)} {title.toLowerCase()}
            </text>
            <text x={tooltipX + 14} y={tooltipY + 84} className={styles.hourlyChartTooltipDetail} fontSize="11" fill="#6b7280">
              {active.details ?? `${integer(active.views)} visualizações · ${integer(active.interactions)} interações`}
            </text>
            {!active.details && <text x={tooltipX + 14} y={tooltipY + 104} className={styles.hourlyChartTooltipDetail} fontSize="11" fill="#6b7280">WhatsApp: {integer(active.whatsapp)}</text>}
          </g>
        )}
        {coords.filter((_, index) => index % 2 === 0 || index === 23).map((point) => (
          <text key={point.hour} x={point.x} y={plotTop + plotHeight + 20} textAnchor="middle" className={styles.hourlyChartAxis} fontSize="11">
            {String(point.hour).padStart(2, "0")}h
          </text>
        ))}
        {!points.some((p) => p.value) && (
          <text x={width / 2} y={plotTop + plotHeight / 2} textAnchor="middle" className={styles.hourlyChartEmpty} fontSize="14" fill="#9ca3af">
            Sem eventos hoje
          </text>
        )}
      </svg>
      <p className={styles.hourlyChartHint} aria-live="polite">
        {active
          ? String(active.hour).padStart(2, "0") + "h · " + (active.details ?? integer(active.views) + " visualizações · " + integer(active.interactions) + " interações · " + integer(active.whatsapp) + " WhatsApp")
          : "Passe o cursor sobre uma hora para ver os detalhes. Hora atual marcada em âmbar."}
      </p>
    </div>
  );
}
