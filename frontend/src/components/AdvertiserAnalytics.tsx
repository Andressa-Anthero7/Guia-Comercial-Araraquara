import { useState } from "react";
import { loadAdvertiserAnalytics, loadAdvertiserAudience, type AdvertiserAudienceReport } from "../api";
import { useEffect, useRef } from "react";
import type { AdvertiserPortalData } from "../api";
import { TrendChart } from "./TrendChart";

const todayInAraraquara = () => new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit",
}).format(new Date());
const shiftDate = (value: string, amount: number) => {
  const date = new Date(`${value}T12:00:00`);
  date.setDate(date.getDate() + amount);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};

const channels = [
  ["whatsapp", "WhatsApp"], ["phone", "Telefone"], ["email", "E-mail"],
  ["website", "Site"], ["instagram", "Instagram"], ["map", "Rotas"],
] as const;

const audienceDimensions = [
  ["region", "Localidade declarada"], ["age", "Faixa etária"], ["gender", "Gênero"],
  ["profile", "Motivo da visita"], ["device", "Dispositivo"], ["source", "Origem da visita"],
] as const;

export function AdvertiserAnalytics({ businesses, metrics }: Pick<AdvertiserPortalData, "businesses" | "metrics">) {
  const [selected, setSelected] = useState("");
  const [view, setView] = useState<"performance" | "audience">("performance");
  const [chartEvent, setChartEvent] = useState<"view" | "contacts" | "whatsapp">("view");
  const [period, setPeriod] = useState("30");
  const [startDate, setStartDate] = useState(() => metrics?.start ?? shiftDate(todayInAraraquara(), -29));
  const [endDate, setEndDate] = useState(() => metrics?.end ?? todayInAraraquara());
  const [reportMetrics, setReportMetrics] = useState(metrics);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [audienceReport, setAudienceReport] = useState<AdvertiserAudienceReport | null>(null);
  const [audienceLoading, setAudienceLoading] = useState(false);
  const [audienceError, setAudienceError] = useState("");
  const requestId = useRef(0);
  const audienceRequestId = useRef(0);
  const filter = businesses.some(b => b.id === selected) ? selected : "";
  useEffect(() => {
    if (!metrics) return;
    setReportMetrics(metrics);
    setStartDate(metrics.start);
    setEndDate(metrics.end);
    setPeriod("30");
  }, [metrics]);
  useEffect(() => () => { requestId.current++; }, []);
  useEffect(() => {
    if (view !== "audience" || !reportMetrics) return;
    const id = ++audienceRequestId.current;
    setAudienceLoading(true);
    setAudienceError("");
    void loadAdvertiserAudience(reportMetrics.start, reportMetrics.end, filter || undefined)
      .then(result => { if (id === audienceRequestId.current) setAudienceReport(result); })
      .catch(reason => { if (id === audienceRequestId.current) setAudienceError(reason instanceof Error ? reason.message : "Não foi possível carregar o perfil do público."); })
      .finally(() => { if (id === audienceRequestId.current) setAudienceLoading(false); });
    return () => { audienceRequestId.current++; };
  }, [view, reportMetrics?.start, reportMetrics?.end, filter]);
  const loadPeriod = async (start: string, end: string) => {
    if (!start || !end || start > end) return;
    const id = ++requestId.current;
    setLoading(true);
    setError("");
    try {
      const result = await loadAdvertiserAnalytics(start, end);
      if (id === requestId.current) setReportMetrics(result);
    } catch (reason) {
      if (id === requestId.current) setError(reason instanceof Error ? reason.message : "Não foi possível atualizar as métricas.");
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  };
  const choosePeriod = (value: string) => {
    setPeriod(value);
    if (value === "custom") return;
    const end = todayInAraraquara();
    const start = shiftDate(end, 1 - Number(value));
    setStartDate(start);
    setEndDate(end);
    void loadPeriod(start, end);
  };
  if (!reportMetrics) return <p role="status">Dados de Analytics indisponíveis. Use Atualizar para tentar novamente.</p>;
  if (!businesses.length) return <p>Nenhum estabelecimento vinculado a esta conta.</p>;
  const rows = businesses.filter(b => !filter || b.id === filter).map(b => ({ id: b.id, name: b.name, views: 0, clicks: 0 }));
  const byId = new Map(rows.map(row => [row.id, row]));
  const counts = new Map<string, number>(channels.map(([key]) => [key, 0]));
  for (const item of reportMetrics.totals) {
    const row = byId.get(String(item.business_id));
    if (!row) continue;
    if (item.event === "view") row.views += item.count;
    else if (counts.has(item.event)) {
      row.clicks += item.count;
      counts.set(item.event, counts.get(item.event)! + item.count);
    }
  }
  const totalViews = rows.reduce((sum, row) => sum + row.views, 0);
  const totalClicks = rows.reduce((sum, row) => sum + row.clicks, 0);
  const days: string[] = [];
  const cursor = new Date(`${reportMetrics.start}T12:00:00`);
  const end = new Date(`${reportMetrics.end}T12:00:00`);
  while (cursor <= end && days.length <= 366) {
    days.push(`${cursor.getFullYear()}-${String(cursor.getMonth() + 1).padStart(2, "0")}-${String(cursor.getDate()).padStart(2, "0")}`);
    cursor.setDate(cursor.getDate() + 1);
  }
  const dailyCounts = new Map<string, number>();
  for (const item of reportMetrics.daily ?? []) {
    if (!byId.has(String(item.business_id))) continue;
    if (filter && String(item.business_id) !== filter) continue;
    const included = chartEvent === "view" ? item.event === "view" : chartEvent === "whatsapp" ? item.event === "whatsapp" : item.event !== "view";
    if (included) dailyCounts.set(item.day, (dailyCounts.get(item.day) ?? 0) + item.count);
  }
  const chartPoints = days.map(day => ({ day, value: dailyCounts.get(day) ?? 0 }));
  const chartTitle = chartEvent === "view" ? "Visualizações" : chartEvent === "whatsapp" ? "Cliques no WhatsApp" : "Interações";
  const chartColor = chartEvent === "view" ? "#1a73e8" : chartEvent === "whatsapp" ? "#188038" : "#34a853";
  const date = (day: string) => day.split("-").reverse().join("/");
  return <section className="advertiser-section">
    <div className="advertiser-toolbar">
      <label className="advertiser-filter">Estabelecimento<select aria-label="Estabelecimento" value={filter} onChange={event => setSelected(event.target.value)}>
        <option value="">Todos os estabelecimentos</option>
        {businesses.map(b => <option key={b.id} value={b.id}>{b.name}</option>)}
      </select></label>
      <div className="advertiser-period-filter">
        <span>Período</span>
        <div className="advertiser-period-options" role="group" aria-label="Período do Analytics">
          {[{ value: "7", label: "7 dias" }, { value: "30", label: "30 dias" }, { value: "90", label: "90 dias" }, { value: "custom", label: "Personalizado" }].map(option => <button key={option.value} type="button" onClick={() => choosePeriod(option.value)} className={period === option.value ? "active" : ""} aria-pressed={period === option.value}>{option.label}</button>)}
        </div>
      </div>
      {period === "custom" && <div className="advertiser-custom-dates">
        <label>De<input aria-label="Data inicial" type="date" value={startDate} max={endDate || todayInAraraquara()} onChange={event => { const value = event.target.value; setStartDate(value); if (value && endDate && value <= endDate) void loadPeriod(value, endDate); }} /></label>
        <label>Até<input aria-label="Data final" type="date" value={endDate} min={startDate} max={todayInAraraquara()} onChange={event => { const value = event.target.value; setEndDate(value); if (startDate && value && startDate <= value) void loadPeriod(startDate, value); }} /></label>
      </div>}
      <p className="advertiser-period-result">{date(reportMetrics.start)} – {date(reportMetrics.end)}</p>
    </div>
    {error && <p className="advertiser-analytics-error" role="alert">{error}</p>}
    {loading && <p className="advertiser-analytics-loading" role="status">Atualizando métricas...</p>}
    <div className="advertiser-section-summary">
      <div><span>Visualizações</span><strong>{totalViews}</strong></div>
      <div><span>Cliques</span><strong>{totalClicks}</strong></div>
      <div><span>WhatsApp</span><strong>{counts.get("whatsapp")}</strong></div>
    </div>
    <div className="advertiser-analytics-view-tabs" role="tablist" aria-label="Relatórios de Analytics">
      <button type="button" role="tab" aria-selected={view === "performance"} className={view === "performance" ? "active" : ""} onClick={() => setView("performance")}>Desempenho</button>
      <button type="button" role="tab" aria-selected={view === "audience"} className={view === "audience" ? "active" : ""} onClick={() => setView("audience")}>Público do estabelecimento</button>
    </div>
    {view === "performance" ? <div className="advertiser-analytics-performance">
    <div className="advertiser-analytics-overview">
    <section className="workspace-card advertiser-analytics-chart-card">
      <div className="advertiser-analytics-chart-heading">
        <div><p className="advertiser-analytics-eyebrow">EVOLUÇÃO DIÁRIA</p><h3>{chartTitle}</h3></div>
        <div className="advertiser-analytics-chart-tabs" role="group" aria-label="Métrica do gráfico">
          {([{ value: "view", label: "Visualizações" }, { value: "contacts", label: "Interações" }, { value: "whatsapp", label: "WhatsApp" }] as const).map(item => <button key={item.value} type="button" onClick={() => setChartEvent(item.value)} className={chartEvent === item.value ? "active" : ""} aria-pressed={chartEvent === item.value}>{item.label}</button>)}
        </div>
      </div>
      <div className="advertiser-analytics-chart-summary"><strong>{chartPoints.reduce((sum, point) => sum + point.value, 0).toLocaleString("pt-BR")}</strong><span>{chartTitle.toLocaleLowerCase("pt-BR")} no período</span></div>
      <TrendChart points={chartPoints} color={chartColor} title={chartTitle} />
    </section>
    <div className="advertiser-analytics-tables">
      <section className="workspace-card"><h3>Cliques por canal</h3><table className="w-full text-left text-sm"><thead><tr><th>Canal</th><th>Cliques</th></tr></thead>
        <tbody>{channels.map(([key, label]) => <tr key={key}><td>{label}</td><td>{counts.get(key)}</td></tr>)}</tbody></table></section>
      <section className="workspace-card"><h3>Desempenho por estabelecimento</h3><table className="w-full text-left text-sm"><thead><tr><th>Estabelecimento</th><th>Visualizações</th><th>Cliques</th></tr></thead>
        <tbody>{rows.map(row => <tr key={row.id}><td>{row.name}</td><td>{row.views}</td><td>{row.clicks}</td></tr>)}</tbody></table></section>
    </div>
    </div>
    <small>As visualizações são únicas aproximadas por estabelecimento e dia. O relatório considera visitantes que aceitaram Analytics.</small>
    </div> : <section className="workspace-card advertiser-audience-panel" aria-label="Perfil do público do estabelecimento" role="tabpanel">
      <div className="advertiser-audience-heading"><div><h3>Pesquisa de público pausada</h3><p>Não solicitamos idade, gênero, localização ou perfil dos visitantes.</p></div><span>{date(reportMetrics.start)} – {date(reportMetrics.end)}</span></div>
      {audienceLoading && <p role="status">Carregando dados do público…</p>}
      {audienceError && <p className="advertiser-analytics-error" role="alert">{audienceError}</p>}
      {!audienceLoading && !audienceError && !audienceReport?.has_data && <p className="advertiser-audience-empty">A coleta de dados demográficos está suspensa durante a revisão de privacidade.</p>}
      {audienceReport?.has_data && <div className="advertiser-audience-grid">{audienceDimensions.map(([key, title]) => {
        const rows = audienceReport.groups[key] ?? [];
        const max = Math.max(1, ...rows.map(row => row.count));
        return <section className="advertiser-audience-card" key={key}><h4>{title}</h4>{rows.length ? <ul>{rows.map(row => <li key={row.value}><span>{row.label}</span><span className="advertiser-audience-bar"><i style={{ width: `${Math.max(6, row.count / max * 100)}%` }} /></span><strong>{row.count}</strong></li>)}</ul> : <p>Sem respostas suficientes</p>}</section>;
      })}</div>}
      <small>Nenhuma resposta nova é coletada ou exibida.</small>
    </section>}
  </section>;
}

