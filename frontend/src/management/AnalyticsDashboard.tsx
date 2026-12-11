import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Activity, ArrowDown, ArrowUp, BarChart3, CalendarDays, Check, ChevronDown, Copy, Eye, Maximize2, MessageCircle, Minus, MousePointerClick, RefreshCw, Search, SlidersHorizontal, X } from "lucide-react";
import { request } from "../api";
import { HourlyChart } from "../components/HourlyChart";

type MetricEvent = "view" | "whatsapp" | "phone" | "email" | "website" | "instagram" | "map" | "about" | "reviews";
type PerformanceFilter = MetricEvent | "all" | "interactions";
type ChartScaleMode = "unit" | "auto";
interface MetricTotal { business_id: number; business__name: string; event: MetricEvent; count: number }
interface DailyMetric extends MetricTotal { day: string }
interface AnalyticsBusiness { id: number; name: string; slug: string }
interface GuideDailyMetric { day: string; visits: number; unique_visitors: number }
interface AnalyticsData { start: string; end: string; totals: MetricTotal[]; daily: DailyMetric[]; guide_daily: GuideDailyMetric[]; businesses: AnalyticsBusiness[] }
interface HourlyMetric { hour: number; event: MetricEvent; count: number }
interface GuideHourlyMetric { hour: number; visits: number; unique_visitors: number }
interface HourlyResponse { date: string; hourly: HourlyMetric[]; guide_hourly: GuideHourlyMetric[] }
interface BusinessTotals {
  id: number; name: string; view: number; whatsapp: number; phone: number; email: number; website: number; instagram: number; map: number; about: number; reviews: number;
}
interface ChartPoint { day: string; value: number; views: number; interactions: number; whatsapp: number; visits: number; uniqueVisitors: number }

const eventNames: Record<MetricEvent, string> = {
  view: "Visualizações", whatsapp: "WhatsApp", phone: "Telefone", email: "E-mail",
  website: "Site", instagram: "Instagram", map: "Como chegar", about: "Conheça nossa empresa", reviews: "Avaliações",
};
const eventKeys = Object.keys(eventNames) as MetricEvent[];
const date = (value: string) => new Date(value + "T12:00:00").toLocaleDateString("pt-BR");
const shortDate = (value: string) => new Date(value + "T12:00:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "2-digit" });
const integer = (value: number) => value.toLocaleString("pt-BR");
const localDateInput = (value: Date) => value.getFullYear() + "-" + String(value.getMonth() + 1).padStart(2, "0") + "-" + String(value.getDate()).padStart(2, "0");
const daysAgo = (days: number) => { const value = new Date(); value.setDate(value.getDate() - days); return localDateInput(value); };
const today = () => localDateInput(new Date());
type AnalyticsTab = "overview" | "performance";
interface AnalyticsUrlState {
  analyticsTab: AnalyticsTab;
  selectedBusinessSlug: string;
  period: string;
  startDate: string;
  endDate: string;
  performanceFilter: PerformanceFilter;
  performanceSort: PerformanceFilter;
  chartEvent: "view" | "contacts" | "whatsapp" | "visits" | "visitors";
  chartScaleMode: ChartScaleMode;
}
const periods = new Set(["today", "yesterday", "7", "30", "90", "custom"]);
const performanceFilters = new Set<string>(["all", "interactions", ...eventKeys]);
const periodFromUrl: Record<string, string> = { hoje: "today", ontem: "yesterday", "7d": "7", "30d": "30", "90d": "90", personalizado: "custom" };
const periodToUrl: Record<string, string> = { today: "hoje", yesterday: "ontem", "7": "7d", "30": "30d", "90": "90d", custom: "personalizado" };
const channelFromUrl: Record<string, PerformanceFilter> = { visualizacoes: "view", interacoes: "interactions" };
const channelToUrl: Partial<Record<PerformanceFilter, string>> = { view: "visualizacoes", interactions: "interacoes" };
const chartFromUrl: Record<string, AnalyticsUrlState["chartEvent"]> = { visualizacoes: "view", interacoes: "contacts", whatsapp: "whatsapp", visitas: "visits", visitantes: "visitors" };
const chartToUrl = { view: "visualizacoes", contacts: "interacoes", whatsapp: "whatsapp", visits: "visitas", visitors: "visitantes" } as const;
const isDateValue = (value: string | null): value is string => {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(`${value}T12:00:00`);
  return !Number.isNaN(parsed.getTime()) && localDateInput(parsed) === value;
};
const periodDates = (period: string) => ({
  startDate: period === "today" ? today() : daysAgo(period === "yesterday" ? 1 : Number(period === "7" ? 6 : period === "90" ? 89 : 29)),
  endDate: period === "yesterday" ? daysAgo(1) : today(),
});
function readAnalyticsUrl(): AnalyticsUrlState {
  const parts = location.pathname.split("/").filter(Boolean);
  const params = new URLSearchParams(location.search);
  const requestedPeriod = periodFromUrl[params.get("periodo") ?? ""] ?? (periods.has(params.get("periodo") ?? "") ? params.get("periodo")! : "30");
  const requestedStart = params.get("inicio");
  const requestedEnd = params.get("fim");
  const validCustomRange = isDateValue(requestedStart) && isDateValue(requestedEnd)
    && requestedStart <= requestedEnd && requestedEnd <= today()
    && (new Date(`${requestedEnd}T12:00:00`).getTime() - new Date(`${requestedStart}T12:00:00`).getTime()) / 86400000 <= 365;
  const dates = requestedPeriod === "custom" && validCustomRange
    ? { startDate: requestedStart!, endDate: requestedEnd! }
    : periodDates(requestedPeriod === "custom" ? "30" : requestedPeriod);
  const requestedChannel = params.get("canal") ?? "all";
  const requestedSort = params.get("ordenar") ?? "view";
  const requestedChart = params.get("grafico") ?? "visualizacoes";
  return {
    analyticsTab: parts[3] === "listagem-desempenho" ? "performance" : "overview",
    selectedBusinessSlug: params.get("anunciante")?.trim() || "all",
    period: requestedPeriod,
    ...dates,
    performanceFilter: channelFromUrl[requestedChannel] ?? (performanceFilters.has(requestedChannel) ? requestedChannel as PerformanceFilter : "all"),
    performanceSort: channelFromUrl[requestedSort] ?? (performanceFilters.has(requestedSort) ? requestedSort as PerformanceFilter : "view"),
    chartEvent: chartFromUrl[requestedChart] ?? "view",
    chartScaleMode: params.get("escala") === "automatica" ? "auto" : "unit",
  };
}
function analyticsUrl(state: AnalyticsUrlState) {
  const path = `/backoffice/gestao/analytics/${state.analyticsTab === "performance" ? "listagem-desempenho" : "visao-geral"}`;
  const params = new URLSearchParams();
  params.set("periodo", periodToUrl[state.period] ?? "30d");
  if (state.selectedBusinessSlug !== "all") params.set("anunciante", state.selectedBusinessSlug);
  if (state.period === "custom") {
    params.set("inicio", state.startDate);
    params.set("fim", state.endDate);
  }
  if (state.performanceFilter !== "all") params.set("canal", channelToUrl[state.performanceFilter] ?? state.performanceFilter);
  if (state.performanceSort !== "view") params.set("ordenar", channelToUrl[state.performanceSort] ?? state.performanceSort);
  if (state.chartEvent !== "view") params.set("grafico", chartToUrl[state.chartEvent]);
  if (state.chartScaleMode === "auto") params.set("escala", "automatica");
  return `${path}?${params.toString()}`;
}
const interactions = (row: BusinessTotals) => eventKeys.reduce((sum, key) => sum + (key === "view" ? 0 : row[key]), 0);
const filterValue = (row: BusinessTotals, filter: PerformanceFilter) => filter === "all" ? row.view + interactions(row) : filter === "interactions" ? interactions(row) : row[filter];
const aggregateBusinesses = (totals: MetricTotal[]) => {
  const rows = new Map<number, BusinessTotals>();
  for (const item of totals) {
    const row = rows.get(item.business_id) ?? { id: item.business_id, name: item.business__name, view: 0, whatsapp: 0, phone: 0, email: 0, website: 0, instagram: 0, map: 0, about: 0, reviews: 0 };
    row[item.event] += item.count;
    rows.set(item.business_id, row);
  }
  return [...rows.values()].sort((a, b) => b.view - a.view || a.name.localeCompare(b.name, "pt-BR"));
};

function TrendChart({ points, color, title, scaleMode, onScaleModeChange }: { points: ChartPoint[]; color: string; title: string; scaleMode: ChartScaleMode; onScaleModeChange: (mode: ChartScaleMode) => void }) {
  const [mobile, setMobile] = useState(() => typeof window !== "undefined" && window.matchMedia("(max-width: 760px)").matches);
  const [hoveredIndex, setHoveredIndex] = useState<number | null>(null);
  const [pinnedIndex, setPinnedIndex] = useState<number | null>(null);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 760px)");
    const update = () => setMobile(media.matches);
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);

  const width = mobile ? 620 : 1100, height = mobile ? 400 : 540;
  const plot = mobile ? { left: 54, right: 18, top: 34, bottom: 56 } : { left: 78, right: 34, top: 38, bottom: 88 };
  const plotWidth = width - plot.left - plot.right;
  const plotHeight = height - plot.top - plot.bottom;
  const maximum = Math.max(0, ...points.map(point => point.value));
  const automaticStep = maximum <= 5 ? 1 : maximum <= 10 ? 2 : maximum <= 20 ? 5 : Math.max(10, Math.ceil((maximum / 4) / 10) * 10);
  const step = scaleMode === "unit" ? 1 : automaticStep;
  const ceiling = scaleMode === "unit" ? Math.max(1, Math.ceil(maximum)) : Math.max(step * 4, Math.ceil(maximum / step) * step);
  const labelTarget = Math.max(1, maximum / 12);
  const labelPower = 10 ** Math.floor(Math.log10(labelTarget));
  const labelRatio = labelTarget / labelPower;
  const labelEvery = scaleMode === "unit" ? (labelRatio <= 1 ? 1 : labelRatio <= 2 ? 2 : labelRatio <= 5 ? 5 : 10) * labelPower : step;
  const unitMarkEvery = Math.max(1, Math.ceil(ceiling / 240));
  const coords = points.map((point, index) => ({
    ...point,
    x: plot.left + (points.length <= 1 ? plotWidth / 2 : (index / (points.length - 1)) * plotWidth),
    y: plot.top + plotHeight - (point.value / ceiling) * plotHeight,
  }));
  const line = coords.map(point => point.x + "," + point.y).join(" ");
  const area = coords.length ? plot.left + "," + (plot.top + plotHeight) + " " + line + " " + (plot.left + plotWidth) + "," + (plot.top + plotHeight) : "";
  const labelStep = Math.max(1, Math.ceil(points.length / 7));
  const ticks = coords.filter((_, index) => index % labelStep === 0 || index === coords.length - 1);
  const activeIndex = pinnedIndex ?? hoveredIndex;
  const active = activeIndex == null ? null : coords[activeIndex];
  const tooltipX = active ? Math.min(width - 458, Math.max(6, active.x + 14)) : 0;
  const tooltipY = active ? Math.max(6, Math.min(height - 158, active.y - 164)) : 0;

  return <div className="analytics-chart-wrap">
    <div className="analytics-chart-scale-row"><span>{scaleMode === "unit" ? `Marcas de ${integer(unitMarkEvery)} em ${integer(unitMarkEvery)} · rótulos a cada ${integer(labelEvery)}` : `Eixo vertical · intervalos de ${integer(step)}`}</span><div className="analytics-chart-scale" role="group" aria-label="Escala do eixo vertical"><button type="button" aria-pressed={scaleMode === "unit"} className={scaleMode === "unit" ? "active" : ""} onClick={() => onScaleModeChange("unit")}>1 em 1</button><button type="button" aria-pressed={scaleMode === "auto"} className={scaleMode === "auto" ? "active" : ""} onClick={() => onScaleModeChange("auto")}>Automática</button></div></div>
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${title} ao longo do período; passe o cursor sobre os pontos para ver os detalhes`} className="analytics-chart-svg">
      <defs><linearGradient id="analytics-chart-fill" x1="0" x2="0" y1="0" y2="1"><stop offset="0%" stopColor={color} stopOpacity=".2" /><stop offset="100%" stopColor={color} stopOpacity="0" /></linearGradient></defs>
      {scaleMode === "unit" ? Array.from({ length: Math.floor(ceiling / unitMarkEvery) + 1 }, (_, index) => index * unitMarkEvery).map(tick => {
        const y = plot.top + plotHeight - (tick / ceiling) * plotHeight;
        const labeled = tick % labelEvery === 0 || tick === ceiling;
        return <g key={tick}><line x1={labeled ? plot.left : plot.left - 5} x2={labeled ? width - plot.right : plot.left} y1={y} y2={y} className={labeled ? "analytics-chart-grid" : "analytics-chart-grid analytics-chart-grid-minor"} />{labeled && <text x={plot.left - 12} y={y + 4} textAnchor="end" className="analytics-chart-axis">{integer(tick)}</text>}</g>;
      }) : [0, 1, 2, 3, 4].map(tick => {
        const y = plot.top + plotHeight - (tick / 4) * plotHeight;
        return <g key={tick}><line x1={plot.left} x2={width - plot.right} y1={y} y2={y} className="analytics-chart-grid" /><text x={plot.left - 12} y={y + 4} textAnchor="end" className="analytics-chart-axis">{integer(step * tick)}</text></g>;
      })}
      {area && <polygon points={area} fill="url(#analytics-chart-fill)" />}
      {coords.length > 1 && <polyline points={line} fill="none" stroke={color} strokeWidth="3" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />}
      {coords.map((point, index) => <g key={point.day} className="analytics-chart-point" tabIndex={0} role="button"
        aria-label={`${date(point.day)}: ${integer(point.value)} ${title.toLocaleLowerCase("pt-BR")}.${title.includes("site") || title.includes("Visitantes") ? ` ${integer(point.visits)} visitas e ${integer(point.uniqueVisitors)} visitantes únicos estimados.` : ` ${integer(point.views)} visualizações, ${integer(point.interactions)} interações e ${integer(point.whatsapp)} cliques no WhatsApp.`}`}
        onMouseEnter={() => setHoveredIndex(index)} onMouseLeave={() => { if (pinnedIndex == null) setHoveredIndex(null); }}
        onFocus={() => setHoveredIndex(index)} onBlur={() => { if (pinnedIndex == null) setHoveredIndex(null); }}
        onClick={() => setPinnedIndex(current => current === index ? null : index)}
        onKeyDown={event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); setPinnedIndex(current => current === index ? null : index); } if (event.key === "Escape") setPinnedIndex(null); }}>
        <circle cx={point.x} cy={point.y} r="13" fill="transparent" className="analytics-chart-hit" />
        <circle cx={point.x} cy={point.y} r={activeIndex === index ? 6 : 4} fill={activeIndex === index ? color : "white"} stroke={color} strokeWidth="2.5" className="analytics-chart-dot" />
        <title>{date(point.day)}: {integer(point.value)} {title.toLocaleLowerCase("pt-BR")}</title>
      </g>)}
      {active && <g className="analytics-chart-tooltip" pointerEvents="none">
        <line x1={active.x} x2={active.x} y1={plot.top} y2={plot.top + plotHeight} stroke={color} strokeDasharray="4 5" strokeOpacity=".45" />
        <circle cx={active.x} cy={active.y} r="8" fill="white" stroke={color} strokeWidth="3" />
        <rect x={tooltipX} y={tooltipY} width="450" height="150" rx="14" />
        <text x={tooltipX + 20} y={tooltipY + 34} className="analytics-chart-tooltip-date">{date(active.day)}</text>
        <text x={tooltipX + 20} y={tooltipY + 68} className="analytics-chart-tooltip-value">{integer(active.value)} {title.toLocaleLowerCase("pt-BR")}</text>
        {title.includes("site") || title.includes("Visitantes") ? <>
          <text x={tooltipX + 20} y={tooltipY + 104} className="analytics-chart-tooltip-detail">Visitas: {integer(active.visits)}</text>
          <text x={tooltipX + 20} y={tooltipY + 130} className="analytics-chart-tooltip-detail">Visitantes únicos estimados: {integer(active.uniqueVisitors)}</text>
        </> : <>
          <text x={tooltipX + 20} y={tooltipY + 104} className="analytics-chart-tooltip-detail">{integer(active.views)} visualizações · {integer(active.interactions)} interações</text>
          <text x={tooltipX + 20} y={tooltipY + 130} className="analytics-chart-tooltip-detail">WhatsApp: {integer(active.whatsapp)} cliques</text>
        </>}
      </g>}
      {ticks.map(point => <text key={point.day + "-label"} x={point.x} y={height - 12} textAnchor="middle" className="analytics-chart-axis">{shortDate(point.day)}</text>)}
      {!points.some(point => point.value) && <text x={width / 2} y={height / 2} textAnchor="middle" className="analytics-chart-empty">Sem eventos neste período</text>}
    </svg>
    <p className="analytics-chart-hint" aria-live="polite">{active ? title.includes("site") || title.includes("Visitantes") ? `${date(active.day)} · ${integer(active.visits)} visitas · ${integer(active.uniqueVisitors)} visitantes únicos estimados` : `${date(active.day)} · ${integer(active.views)} visualizações · ${integer(active.interactions)} interações · ${integer(active.whatsapp)} cliques no WhatsApp` : "Passe o cursor sobre um ponto ou selecione-o para consultar os detalhes do dia."}</p>
  </div>;
}

export function AnalyticsDashboard() {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [previousData, setPreviousData] = useState<AnalyticsData | null>(null);
  const [hourlyData, setHourlyData] = useState<HourlyMetric[]>([]);
  const [guideHourlyData, setGuideHourlyData] = useState<GuideHourlyMetric[]>([]);
  const [hourlyUpdatedAt, setHourlyUpdatedAt] = useState<Date | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [urlState, setUrlState] = useState<AnalyticsUrlState>(readAnalyticsUrl);
  const { analyticsTab, selectedBusinessSlug, period, startDate, endDate, performanceFilter, performanceSort, chartEvent, chartScaleMode } = urlState;
  const [businessPickerOpen, setBusinessPickerOpen] = useState(false);
  const [businessPickerQuery, setBusinessPickerQuery] = useState("");
  const businessPickerRef = useRef<HTMLDivElement>(null);
  const [performanceOpen, setPerformanceOpen] = useState(false);
  const [performanceQuery, setPerformanceQuery] = useState("");
  const [linkCopyStatus, setLinkCopyStatus] = useState<"idle" | "copied" | "manual">("idle");
  const [expandedBusiness, setExpandedBusiness] = useState<number | null>(null);
  const closePerformanceRef = useRef<HTMLButtonElement>(null);

  const updateUrlState = (patch: Partial<AnalyticsUrlState>, replace = false) => {
    const next = { ...urlState, ...patch };
    const nextUrl = analyticsUrl(next);
    if (`${location.pathname}${location.search}` !== nextUrl) {
      history[replace ? "replaceState" : "pushState"]({}, "", nextUrl);
    }
    setUrlState(next);
  };
  const copyAnalyticsLink = async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      setLinkCopyStatus("copied");
    } catch {
      setLinkCopyStatus("manual");
    }
    window.setTimeout(() => setLinkCopyStatus("idle"), 2500);
  };

  useEffect(() => {
    const canonicalUrl = analyticsUrl(urlState);
    if (`${location.pathname}${location.search}` !== canonicalUrl) history.replaceState({}, "", canonicalUrl);
    const restore = () => setUrlState(readAnalyticsUrl());
    addEventListener("popstate", restore);
    return () => removeEventListener("popstate", restore);
  // Normalize the legacy analytics URL once; later history entries come from user actions.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const load = useCallback(async () => {
    if (!startDate || !endDate) {
      setError("Selecione as datas inicial e final do período.");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    setPreviousData(null);
    try {
      const params = new URLSearchParams({ start: startDate, end: endDate });
      const selectedStart = new Date(`${startDate}T12:00:00`);
      const selectedEnd = new Date(`${endDate}T12:00:00`);
      const rangeDays = Math.round((selectedEnd.getTime() - selectedStart.getTime()) / 86400000) + 1;
      const previousEnd = new Date(selectedStart);
      previousEnd.setDate(previousEnd.getDate() - 1);
      const previousStart = new Date(previousEnd);
      previousStart.setDate(previousStart.getDate() - rangeDays + 1);
      const previousParams = new URLSearchParams({ start: localDateInput(previousStart), end: localDateInput(previousEnd) });
      const currentRequest = request<AnalyticsData>(`/api/backoffice/analytics/?${params.toString()}`);
      const previousRequest = request<AnalyticsData>(`/api/backoffice/analytics/?${previousParams.toString()}`).catch(() => null);
      const [current, previous] = await Promise.all([currentRequest, previousRequest]);
      setData(current);
      setPreviousData(previous);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Não foi possível carregar o analytics.");
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate]);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => {
    const close = (event: PointerEvent) => {
      if (event.target instanceof Node && !businessPickerRef.current?.contains(event.target)) setBusinessPickerOpen(false);
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, []);
  useEffect(() => {
    if (!performanceOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    closePerformanceRef.current?.focus();
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setPerformanceOpen(false); };
    document.addEventListener("keydown", closeOnEscape);
    return () => { document.body.style.overflow = previousOverflow; document.removeEventListener("keydown", closeOnEscape); };
  }, [performanceOpen]);

  const selectedBusinessInfo = data?.businesses.find(item => item.slug === selectedBusinessSlug);
  const loadHourly = useCallback(async () => {
    if (period !== "today") {
      setHourlyData([]);
      return;
    }
    try {
      const query = selectedBusinessInfo ? `?business_id=${selectedBusinessInfo.id}` : "";
      const response = await request<HourlyResponse>(`/api/backoffice/analytics/hourly/${query}`);
      setHourlyData(Array.isArray(response.hourly) ? response.hourly : []);
      setGuideHourlyData(Array.isArray(response.guide_hourly) ? response.guide_hourly : []);
      setHourlyUpdatedAt(new Date());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Não foi possível carregar o gráfico por hora.");
    }
  }, [period, selectedBusinessInfo?.id]);
  useEffect(() => {
    void loadHourly();
    if (period !== "today") return;
    const interval = window.setInterval(() => void loadHourly(), 5 * 60 * 1000);
    return () => window.clearInterval(interval);
  }, [loadHourly, period]);

  const filteredTotals = (data?.totals ?? []).filter(item => selectedBusinessSlug === "all" || item.business_id === selectedBusinessInfo?.id);
  const filteredDaily = (data?.daily ?? []).filter(item => selectedBusinessSlug === "all" || item.business_id === selectedBusinessInfo?.id);
  const allBusinesses = useMemo(() => aggregateBusinesses(data?.totals ?? []), [data?.totals]);
  const previousBusinesses = useMemo(() => aggregateBusinesses(previousData?.totals ?? []), [previousData?.totals]);
  const businesses = selectedBusinessSlug === "all" ? allBusinesses : allBusinesses.filter(row => row.id === selectedBusinessInfo?.id);
  const currentRankById = new Map(allBusinesses.map((row, index) => [row.id, index + 1]));
  const previousRankById = new Map(previousBusinesses.map((row, index) => [row.id, index + 1]));
  const positionChange = (id: number) => {
    const currentRank = currentRankById.get(id);
    const previousRank = previousRankById.get(id);
    if (!previousData) return { kind: "unknown", label: "Sem comparativo" };
    if (!previousRank) return { kind: "new", label: "Novo no ranking" };
    if (!currentRank || currentRank === previousRank) return { kind: "stable", label: "Manteve" };
    if (currentRank < previousRank) { const places = previousRank - currentRank; return { kind: "up", label: `Subiu ${places} ${places === 1 ? "posição" : "posições"}` }; }
    const places = currentRank - previousRank;
    return { kind: "down", label: `Desceu ${places} ${places === 1 ? "posição" : "posições"}` };
  };
  const visibleBusinesses = businesses.filter(row => row.name.toLocaleLowerCase("pt-BR").includes(query.trim().toLocaleLowerCase("pt-BR")));
  const selectedBusinessName = selectedBusinessInfo?.name ?? (selectedBusinessSlug === "all" ? "" : selectedBusinessSlug);
  const businessOptions = (data?.businesses ?? []).filter(item => item.name.toLocaleLowerCase("pt-BR").includes(businessPickerQuery.trim().toLocaleLowerCase("pt-BR")));
  const eventTotals = filteredTotals.reduce<Record<string, number>>((result, row) => { result[row.event] = (result[row.event] ?? 0) + row.count; return result; }, {});
  const views = eventTotals.view ?? 0;
  const contacts = Object.entries(eventTotals).reduce((total, [key, count]) => total + (key === "view" ? 0 : count), 0);
  const days = useMemo(() => {
    const result: string[] = [];
    const cursor = new Date(`${startDate}T12:00:00`);
    const end = new Date(`${endDate}T12:00:00`);
    while (cursor <= end && result.length <= 366) { result.push(localDateInput(cursor)); cursor.setDate(cursor.getDate() + 1); }
    return result;
  }, [startDate, endDate]);
  const chartPointMap = new Map<string, ChartPoint>();
  for (const day of days) chartPointMap.set(day, { day, value: 0, views: 0, interactions: 0, whatsapp: 0, visits: 0, uniqueVisitors: 0 });
  for (const row of data?.guide_daily ?? []) {
    const point = chartPointMap.get(row.day);
    if (point) { point.visits = row.visits; point.uniqueVisitors = row.unique_visitors; }
  }
  for (const row of filteredDaily) {
    const point = chartPointMap.get(row.day);
    if (!point) continue;
    if (row.event === "view") point.views += row.count;
    else point.interactions += row.count;
    if (row.event === "whatsapp") point.whatsapp += row.count;
    if (chartEvent === "view" ? row.event === "view" : chartEvent === "whatsapp" ? row.event === "whatsapp" : chartEvent === "contacts" && row.event !== "view") point.value += row.count;
  }
  if (chartEvent === "visits" || chartEvent === "visitors") for (const point of chartPointMap.values()) point.value = chartEvent === "visits" ? point.visits : point.uniqueVisitors;
  const chartPoints = days.map(day => chartPointMap.get(day)!).filter(Boolean);
  const chartTitle = chartEvent === "view" ? "Visualizações" : chartEvent === "whatsapp" ? "Cliques no WhatsApp" : chartEvent === "contacts" ? "Interações" : chartEvent === "visits" ? "Visitas ao site" : "Visitantes únicos estimados";
  const chartColor = chartEvent === "view" ? "#1a73e8" : chartEvent === "whatsapp" ? "#188038" : chartEvent === "contacts" ? "#34a853" : chartEvent === "visits" ? "#7357d5" : "#d97706";
  const hourlyPoints = Array.from({ length: 24 }, (_, hour) => ({ hour, value: 0, views: 0, interactions: 0, whatsapp: 0, details: undefined as string | undefined }));
  for (const row of hourlyData) {
    if (!Number.isInteger(row.hour) || row.hour < 0 || row.hour > 23) continue;
    const point = hourlyPoints[row.hour];
    if (row.event === "view") point.views += row.count;
    else point.interactions += row.count;
    if (row.event === "whatsapp") point.whatsapp += row.count;
  }
  for (const point of hourlyPoints) point.value = chartEvent === "view" ? point.views : chartEvent === "whatsapp" ? point.whatsapp : point.interactions;
  if (chartEvent === "visits" || chartEvent === "visitors") {
    for (const row of guideHourlyData) if (hourlyPoints[row.hour]) {
      hourlyPoints[row.hour].value = chartEvent === "visits" ? row.visits : row.unique_visitors;
      hourlyPoints[row.hour].details = `Visitas: ${integer(row.visits)} · Visitantes únicos: ${integer(row.unique_visitors)}`;
    }
    for (const point of hourlyPoints) point.details ??= "Visitas: 0 · Visitantes únicos: 0";
  }
  const selectedSeries = period === "today"
    ? hourlyPoints.map(point => ({ label: `${String(point.hour).padStart(2, "0")}h`, value: point.value }))
    : chartPoints.map(point => ({ label: date(point.day), value: point.value }));
  const selectedTotal = selectedSeries.reduce((sum, point) => sum + point.value, 0);
  const selectedAverage = selectedSeries.length ? selectedTotal / selectedSeries.length : 0;
  const selectedPeak = selectedSeries.reduce((peak, point) => point.value > peak.value ? point : peak, { label: "—", value: 0 });
  const selectedAverageLabel = period === "today" ? "MÉDIA POR HORA" : "MÉDIA DIÁRIA";
  const selectedPeakLabel = period === "today" ? "PICO DO DIA" : "PICO DO PERÍODO";
  const choosePeriod = (value: string) => {
    if (value === "custom") {
      updateUrlState({ period: value, ...(period === "custom" ? {} : periodDates(period)) });
      return;
    }
    updateUrlState({ period: value, ...periodDates(value) });
  };
  const performanceBusinesses = businesses
    .filter(row => row.name.toLocaleLowerCase("pt-BR").includes(performanceQuery.trim().toLocaleLowerCase("pt-BR")))
    .filter(row => performanceFilter === "all" || filterValue(row, performanceFilter) > 0)
    .sort((a, b) => filterValue(b, performanceSort) - filterValue(a, performanceSort) || a.name.localeCompare(b.name, "pt-BR"));
  const performanceTotal = performanceBusinesses.reduce((sum, row) => sum + filterValue(row, performanceFilter), 0);
  const periodOptions = [
    { value: "today", label: "Hoje" }, { value: "yesterday", label: "Ontem" },
    ...["7", "30", "90"].map(value => ({ value, label: `${value} dias` })), { value: "custom", label: "Personalizado" },
  ];
  const filterOptions: Array<{ value: PerformanceFilter; label: string }> = [
    { value: "all", label: "Todos os canais" }, { value: "view", label: "Visualizações" }, { value: "interactions", label: "Todas as interações" },
    ...eventKeys.filter(key => key !== "view").map(key => ({ value: key, label: eventNames[key] })),
  ];

  return <div className="analytics-dashboard">
    <div className="mg-page-heading analytics-hero">
      <div><h1>Analytics</h1><p>Desempenho dos estabelecimentos no período selecionado.</p></div>
      <div className="analytics-header-actions"><button type="button" className="mg-secondary" onClick={() => void copyAnalyticsLink()} aria-live="polite"><Copy size={16} />{linkCopyStatus === "copied" ? "Link copiado" : linkCopyStatus === "manual" ? "Copie o endereço do navegador" : "Copiar link"}</button><button type="button" className="mg-secondary analytics-refresh" onClick={() => { void load(); if (period === "today") void loadHourly(); }} disabled={loading}><RefreshCw size={16} className={loading ? "animate-spin" : ""} />Atualizar dados</button></div>
    </div>

    <section className="mg-panel analytics-toolbar mb-5">
      <div className="analytics-toolbar-row">
        <div className="analytics-business-filter" ref={businessPickerRef}>
          <label htmlFor="analytics-business-search"><span><SlidersHorizontal size={14} />ESTABELECIMENTO</span></label>
          <div className="analytics-business-picker">
            <Search size={17} />
            <input id="analytics-business-search" role="combobox" aria-autocomplete="list" aria-expanded={businessPickerOpen} aria-controls="analytics-business-options" placeholder="Todos os estabelecimentos" value={businessPickerOpen ? businessPickerQuery : selectedBusinessSlug === "all" ? "" : selectedBusinessName} onFocus={() => { setBusinessPickerQuery(""); setBusinessPickerOpen(true); }} onChange={event => { setBusinessPickerQuery(event.target.value); setBusinessPickerOpen(true); }} />
            <button type="button" aria-label="Abrir lista de estabelecimentos" onClick={() => { setBusinessPickerQuery(""); setBusinessPickerOpen(open => !open); }}><ChevronDown size={16} /></button>
            {businessPickerOpen && <div className="analytics-business-options" id="analytics-business-options" role="listbox">
              <button type="button" role="option" aria-selected={selectedBusinessSlug === "all"} onClick={() => { updateUrlState({ selectedBusinessSlug: "all" }); setBusinessPickerQuery(""); setBusinessPickerOpen(false); }}><span>Todos os estabelecimentos</span>{selectedBusinessSlug === "all" && <Check size={16} />}</button>
              {businessOptions.map(business => <button key={business.id} type="button" role="option" aria-selected={selectedBusinessSlug === business.slug} onClick={() => { updateUrlState({ selectedBusinessSlug: business.slug }); setBusinessPickerQuery(""); setBusinessPickerOpen(false); }}><span>{business.name}</span>{selectedBusinessSlug === business.slug && <Check size={16} />}</button>)}
              {!businessOptions.length && <p>Nenhum estabelecimento encontrado.</p>}
            </div>}
          </div>
        </div>
        <div className="analytics-period-filter" role="group" aria-label="Período do analytics">
          <span><CalendarDays size={14} />PERÍODO</span>
          <div className="analytics-period-options">
            {periodOptions.map(option => <button key={option.value} type="button" aria-pressed={period === option.value} onClick={() => choosePeriod(option.value)} className={period === option.value ? "active" : ""}>{option.label}</button>)}
          </div>
        </div>
        {period === "custom" && <div className="analytics-custom-dates">
          <label><span>DE</span><input aria-label="Data inicial" type="date" value={startDate} max={endDate} onChange={event => updateUrlState({ period: "custom", startDate: event.target.value })} /></label>
          <label><span>ATÉ</span><input aria-label="Data final" type="date" value={endDate} min={startDate} max={today()} onChange={event => updateUrlState({ period: "custom", endDate: event.target.value })} /></label>
        </div>}
      </div>
    </section>

    {error && <div className="mg-error" role="alert">{error}<button onClick={() => void load()}>Tentar novamente</button></div>}
    {loading && !data && <p className="analytics-loading" role="status"><Activity size={17} />Preparando seus indicadores…</p>}
    {data && <>
      <div className="analytics-period-bar">
      <p className="analytics-context">{date(data.start)} – {date(data.end)} <span>·</span> {selectedBusinessSlug !== "all" ? selectedBusinessName || "Estabelecimento" : "Visão consolidada"} <small>Inclui somente visitantes que aceitaram Analytics</small></p>
      <div className="analytics-view-tabs" role="tablist" aria-label="Seções do Analytics">
        <button type="button" role="tab" aria-selected={analyticsTab === "overview"} className={analyticsTab === "overview" ? "active" : ""} onClick={() => updateUrlState({ analyticsTab: "overview" })}><BarChart3 size={16} />Visão geral</button>
        <button type="button" role="tab" aria-selected={analyticsTab === "performance"} className={analyticsTab === "performance" ? "active" : ""} onClick={() => updateUrlState({ analyticsTab: "performance" })}><Activity size={16} />Listagem de desempenho</button>
      </div>
      </div>
      {analyticsTab === "overview" && <>
      <div className="analytics-kpi-grid analytics-kpi-dynamic">
        <div className="analytics-kpi analytics-kpi-primary"><span className="analytics-kpi-icon"><BarChart3 size={18} /></span><span className="analytics-kpi-label">{chartTitle.toLocaleUpperCase("pt-BR")}</span><strong>{integer(selectedTotal)}</strong><small>Total da métrica no período selecionado</small></div>
        <div className="analytics-kpi"><span className="analytics-kpi-icon analytics-icon-blue"><CalendarDays size={18} /></span><span className="analytics-kpi-label">{selectedAverageLabel}</span><strong>{selectedAverage.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}</strong><small>Calculada conforme as datas configuradas</small></div>
        <div className="analytics-kpi"><span className="analytics-kpi-icon analytics-icon-green"><ArrowUp size={18} /></span><span className="analytics-kpi-label">{selectedPeakLabel}</span><strong>{integer(selectedPeak.value)}</strong><small>{selectedPeak.value ? selectedPeak.label : "Sem eventos no intervalo"}</small></div>
      </div>
      <div hidden className="analytics-kpi-grid analytics-kpi-legacy">
        <div className="analytics-kpi analytics-kpi-primary"><span className="analytics-kpi-icon"><Eye size={18} /></span><span className="analytics-kpi-label">VISUALIZAÇÕES</span><strong>{integer(views)}</strong><small>Únicas aproximadas por dia</small></div>
        <div className="analytics-kpi"><span className="analytics-kpi-icon analytics-icon-blue"><MousePointerClick size={18} /></span><span className="analytics-kpi-label">INTERAÇÕES</span><strong>{integer(contacts)}</strong><small>Cliques em contato e rotas</small></div>
        <div className="analytics-kpi"><span className="analytics-kpi-icon analytics-icon-green"><MessageCircle size={18} /></span><span className="analytics-kpi-label">WHATSAPP</span><strong>{integer(eventTotals.whatsapp ?? 0)}</strong><small>Cliques para conversar</small></div>
      </div>

      <div className="analytics-overview-lower">
      <section className="mg-panel analytics-card analytics-trend-card mt-5">
        <div className="analytics-card-heading">
          <div><p className="analytics-card-eyebrow">EVOLUÇÃO {period === "today" ? "POR HORA" : "DIÁRIA"}</p><h2>{chartTitle}</h2><p>{chartEvent === "visits" || chartEvent === "visitors" ? "Dados do site público, sem filtro por estabelecimento." : "Acompanhe o ritmo das interações no intervalo selecionado."}</p></div>
          <div className="analytics-chart-tabs" role="group" aria-label="Métrica do gráfico">
            {([{ value: "view", label: "Visualizações" }, { value: "contacts", label: "Interações" }, { value: "whatsapp", label: "WhatsApp" }, { value: "visits", label: "Visitas" }, { value: "visitors", label: "Visitantes únicos" }] as const).map(item => <button key={item.value} type="button" aria-pressed={chartEvent === item.value} onClick={() => updateUrlState({ chartEvent: item.value })} className={chartEvent === item.value ? "active" : ""}>{item.label}</button>)}
          </div>
        </div>
        <div className="analytics-chart-summary"><strong>{integer(chartPoints.reduce((sum, point) => sum + point.value, 0))}</strong><span>{chartTitle.toLowerCase()} no período</span></div>
        {period === "today"
          ? <><HourlyChart points={hourlyPoints} color={chartColor} title={chartTitle} currentHour={new Date().getHours()} scaleMode={chartScaleMode} onScaleModeChange={value => updateUrlState({ chartScaleMode: value })} /><p className="analytics-chart-hint">00h00–23h59 · atualização automática a cada 5 minutos{hourlyUpdatedAt ? ` · atualizado às ${hourlyUpdatedAt.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })}` : ""}</p></>
          : <TrendChart points={chartPoints} color={chartColor} title={chartTitle} scaleMode={chartScaleMode} onScaleModeChange={value => updateUrlState({ chartScaleMode: value })} />}
      </section>

      <section className="mg-panel analytics-card analytics-channel-card mt-5">
        <div className="analytics-card-heading"><div><p className="analytics-card-eyebrow">CANAIS DE AÇÃO</p><h2>O que os clientes fazem</h2><p>Volume de cada ação no período selecionado.</p></div><span className="analytics-heading-icon"><BarChart3 size={18} /></span></div>
        <div className="analytics-channel-grid">
          {eventKeys.filter(key => key !== "view").map((key, index) => {
            const value = eventTotals[key] ?? 0;
            const max = Math.max(1, ...eventKeys.filter(event => event !== "view").map(event => eventTotals[event] ?? 0));
            return <article key={key} className="analytics-channel"><span className={"analytics-channel-number tone-" + index}>{String(index + 1).padStart(2, "0")}</span><div className="analytics-channel-content"><div><strong>{eventNames[key]}</strong><b>{integer(value)}</b></div><div className="analytics-channel-track"><span style={{ width: `${Math.min(100, (value / max) * 100)}%` }} /></div></div></article>;
          })}
        </div>
       </section>
       </div>
       </>}

      {analyticsTab === "performance" && <section className="mg-panel analytics-card analytics-results-card mt-5">
        <div className="analytics-card-heading analytics-results-heading"><div><p className="analytics-card-eyebrow">RANKING DO PERÍODO</p><h2>Desempenho por estabelecimento</h2><p>{businesses.length} estabelecimentos · comparação com {previousData ? `${date(previousData.start)} – ${date(previousData.end)}` : "o período anterior indisponível"}.</p></div>
          <div className="analytics-results-actions">
            <label className="analytics-search"><Search size={16} /><input aria-label="Buscar estabelecimento no analytics" placeholder="Buscar estabelecimento" value={query} onChange={event => setQuery(event.target.value)} /></label>
            <button type="button" className="analytics-expand-button" onClick={() => setPerformanceOpen(true)}><Maximize2 size={16} />Ampliar e filtrar lista</button>
          </div>
        </div>
        {visibleBusinesses.length ? <div className="analytics-table-scroll"><table className="analytics-table">
          <thead><tr><th>ESTABELECIMENTO</th><th>POSIÇÃO</th><th>MOVIMENTO</th>{eventKeys.map(key => <th key={key}>{eventNames[key]}</th>)}</tr></thead>
          <tbody>{visibleBusinesses.map(row => {
            const currentRank = currentRankById.get(row.id);
            const movement = positionChange(row.id);
            return <tr key={row.id}><th scope="row"><span className="analytics-business-name">{row.name}</span></th><td>{currentRank ? `#${currentRank}` : "—"}</td><td><span className={`analytics-position-change analytics-position-${movement.kind}`}>{movement.kind === "up" ? <ArrowUp size={15} /> : movement.kind === "down" ? <ArrowDown size={15} /> : movement.kind === "stable" ? <Minus size={15} /> : null}{movement.label}</span></td>{eventKeys.map(key => <td key={key} className={key === "view" ? "analytics-table-views" : ""}>{integer(row[key])}</td>)}</tr>;
          })}</tbody>
        </table></div> : <div className="analytics-empty"><BarChart3 size={22} /><strong>{query ? "Nenhum resultado para essa busca" : "Sem métricas neste período"}</strong><span>{query ? "Tente outro nome de estabelecimento." : "Altere as datas ou selecione outro estabelecimento."}</span></div>}
      </section>}
    </>}

    {performanceOpen && <div className="analytics-modal-backdrop" role="presentation" onMouseDown={event => { if (event.target === event.currentTarget) setPerformanceOpen(false); }}>
      <section className="analytics-performance-modal" role="dialog" aria-modal="true" aria-labelledby="analytics-performance-title" tabIndex={-1}>
        <header className="analytics-performance-header"><div><p className="analytics-card-eyebrow">ANÁLISE DETALHADA</p><h2 id="analytics-performance-title">Desempenho por estabelecimento</h2><p>{data ? `${date(data.start)} – ${date(data.end)}` : ""} · {selectedBusinessSlug === "all" ? "Todos os estabelecimentos" : selectedBusinessName}</p></div><button ref={closePerformanceRef} type="button" className="analytics-modal-close" aria-label="Fechar detalhes de desempenho" onClick={() => setPerformanceOpen(false)}><X size={21} /></button></header>
        <div className="analytics-performance-tools">
          <label className="analytics-search"><Search size={16} /><input aria-label="Buscar na lista detalhada" placeholder="Buscar estabelecimento" value={performanceQuery} onChange={event => setPerformanceQuery(event.target.value)} /></label>
          <label><span>FILTRAR POR CANAL</span><select aria-label="Filtrar por canal" value={performanceFilter} onChange={event => updateUrlState({ performanceFilter: event.target.value as PerformanceFilter })}>{filterOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
          <label><span>ORDENAR POR</span><select aria-label="Ordenar resultados por" value={performanceSort} onChange={event => updateUrlState({ performanceSort: event.target.value as PerformanceFilter })}>{filterOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}</select></label>
        </div>
        <div className="analytics-performance-summary"><div><span>ESTABELECIMENTOS</span><strong>{integer(performanceBusinesses.length)}</strong></div><div><span>{filterOptions.find(option => option.value === performanceFilter)?.label.toLocaleUpperCase("pt-BR")}</span><strong>{integer(performanceTotal)}</strong></div><div><span>VISUALIZAÇÕES</span><strong>{integer(performanceBusinesses.reduce((sum, row) => sum + row.view, 0))}</strong></div><div><span>INTERAÇÕES</span><strong>{integer(performanceBusinesses.reduce((sum, row) => sum + interactions(row), 0))}</strong></div></div>
        <div className="analytics-performance-table-scroll"><table className="analytics-performance-table">
          <thead><tr><th>ESTABELECIMENTO</th><th>VISUALIZAÇÕES</th><th>INTERAÇÕES</th><th>AÇÕES / VISUALIZAÇÕES</th><th>WHATSAPP</th><th>TELEFONE</th><th>E-MAIL</th><th>SITE</th><th>INSTAGRAM</th><th>ROTAS</th><th>CONHE&#xC7;A NOSSA EMPRESA</th><th>AVALIA&#xC7;&#xD5;ES</th><th>DETALHES</th></tr></thead>
          <tbody>{performanceBusinesses.map((row, index) => <Fragment key={row.id}>
            <tr key={row.id}>
              <th scope="row"><span className="analytics-rank">{String(index + 1).padStart(2, "0")}</span><span className="analytics-business-name">{row.name}</span></th>
              <td className="analytics-table-views">{integer(row.view)}</td><td>{integer(interactions(row))}</td><td>{row.view ? `${(interactions(row) / row.view * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%` : "—"}</td><td>{integer(row.whatsapp)}</td><td>{integer(row.phone)}</td><td>{integer(row.email)}</td><td>{integer(row.website)}</td><td>{integer(row.instagram)}</td><td>{integer(row.map)}</td><td>{integer(row.about)}</td><td>{integer(row.reviews)}</td>
              <td><button type="button" className="analytics-row-detail" aria-expanded={expandedBusiness === row.id} aria-label={`${expandedBusiness === row.id ? "Ocultar" : "Ver"} detalhes de ${row.name}`} onClick={() => setExpandedBusiness(current => current === row.id ? null : row.id)}>{expandedBusiness === row.id ? "Ocultar" : "Detalhar"}<ChevronDown size={15} /></button></td>
            </tr>
            {expandedBusiness === row.id && <tr key={`${row.id}-detail`} className="analytics-expanded-row"><td colSpan={3 + eventKeys.length}><div className="analytics-expanded-content"><div className="analytics-expanded-intro"><strong>{row.name}</strong><span>{integer(row.view)} visualizações, {integer(interactions(row))} interações e {row.view ? `${(interactions(row) / row.view * 100).toLocaleString("pt-BR", { maximumFractionDigits: 1 })}% de ações por visualização` : "sem visualizações no período"}</span></div><div className="analytics-expanded-channels">{eventKeys.filter(key => key !== "view").map(key => {
              const value = row[key], total = interactions(row), share = total ? Math.round(value / total * 100) : 0;
              return <div key={key} className="analytics-expanded-channel"><span>{eventNames[key]}</span><strong>{integer(value)} <small>{share}% das interações</small></strong><div className="analytics-channel-track"><span style={{ width: `${share}%` }} /></div></div>;
            })}</div></div></td></tr>}
          </Fragment>)}</tbody>
        </table>{!performanceBusinesses.length && <div className="analytics-empty"><BarChart3 size={22} /><strong>{performanceQuery ? "Nenhum estabelecimento encontrado" : "Sem resultados para este canal"}</strong><span>Ajuste a busca ou escolha outro canal.</span></div>}</div>
        <footer className="analytics-performance-footer"><span>Os dados incluem apenas visitantes que aceitaram o uso de Analytics.</span><button type="button" className="analytics-modal-done" onClick={() => setPerformanceOpen(false)}>Concluir</button></footer>
      </section>
    </div>}
  </div>;
}
