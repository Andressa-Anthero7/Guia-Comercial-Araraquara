import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { BrandLogo } from "../components/BrandLogo";
import { BusinessCard } from "../components/BusinessCard";
import { Faq } from "../components/Faq";
import {
  ArrowLeft,
  ArrowDown,
  ArrowUp,
  ArrowUpRight,
  BarChart3,
  Building2,
  Check,
  ChevronLeft,
  ChevronRight,
  Download,
  ImagePlus,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  RefreshCw,
  Search,
  Share2,
  Upload,
  X,
} from "lucide-react";
import { BackofficeSession, ensureCsrf, mapBusiness, request } from "../api";
import { Business } from "../types";
import { NotificationCenter } from "../components/NotificationCenter";
import { AnalyticsDashboard } from "./AnalyticsDashboard";
import { SocialMediaHub } from "./SocialMediaHub";
import { AdvertiserOnboarding } from "../components/AdvertiserOnboarding";
import { BusinessManagementModal } from "../components/BusinessManagementModal";
import { optimizeImageFile, parseTags } from "../utils/content";
import { BACKOFFICE_VERSION } from "../version";
import { refreshCategories } from "../categories";
import {
  Field,
  RecordData,
  Resource,
  resourceByKey,
  resources,
} from "./resources";
import "./management.css";

interface Props {
  onSaveBusiness: (business: Business) => Promise<void>;
  onChangeBusinessStatus: (
    business: Business,
    status: NonNullable<Business["status"]>,
  ) => Promise<void>;
  onDeleteBusiness: (business: Business) => Promise<void>;
  onBusinessCreated: (business: Business) => void;
  onExit: () => void | Promise<void>;
  onLogout: () => void | Promise<void>;
  session: BackofficeSession;
}
interface DashboardSummary {
  total_businesses: number;
  published_businesses: number;
  paid_businesses: number;
  pending_businesses: number;
  pending_reviews: number;
  ads_in_review: number;
  open_amount: number | string;
  open_count: number;
  overdue_amount: number | string;
  overdue_count: number;
}
const newLabel = (resource: Resource) =>
  `${["categories", "tags", "reviews", "subscriptions", "invoices"].includes(resource.key) ? "Nova" : "Novo"} ${resource.singular}`;
const apiPath = (key: string, id?: string | number) =>
  `/api/backoffice/${key}/${id == null ? "" : `${encodeURIComponent(id)}/`}`;
const money = (value: any) =>
  Number(value || 0).toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
const localToday = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const visibleStatus = (resource: Resource, row: RecordData) =>
  resource.key === "invoices" &&
  row.status === "open" &&
  row.due_date < localToday()
    ? "overdue"
    : row[resource.filter || "status"];
const errorMessage = (error: unknown) =>
  error instanceof Error
    ? error.message
    : "Não foi possível concluir a operação.";
const routePath = (key: string, id?: any) =>
  `/backoffice/gestao/${key}${id == null ? "" : `/${encodeURIComponent(id)}`}`;
const uuidV4 = "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}";
const draftAddress = (ad: RecordData) =>
  `${routePath("advertisements", "novo")}=${ad.route_uuid}/${ad.business_route_uuid ? `estabelecimento=${ad.business_route_uuid}/` : ""}`;
const advertisementDraftPath = new RegExp(`^novo=(${uuidV4})(?:/estabelecimento=(${uuidV4}))?$`, "i");
const currentRoute = (): { key: string; id: string; draftBusiness?: string; draft?: boolean; editorKey: string } => {
  const parts = location.pathname.split("/").filter(Boolean);
  const editorKey = location.pathname;
  if (parts[1] === "gestao" && parts[2] === "advertisements" && parts[3]?.startsWith("novo=")) {
    const match = advertisementDraftPath.exec(parts.slice(3).join("/"));
    return { key: "advertisements", id: match?.[1].toLowerCase() ?? "invalid", draftBusiness: match?.[2]?.toLowerCase(), draft: true, editorKey };
  }
  if (parts[1] === "gestao" && parts[2] === "advertisements" && parts[3] === "novo" && parts.length > 4) {
    return { key: "advertisements", id: "invalid", draft: true, editorKey };
  }
  if (parts[1] === "gestao")
    return {
      key: parts[2] || "dashboard",
      editorKey,
      id: parts[3] ? decodeURIComponent(parts[3]) : "",
    };
  if (parts[1] === "estabelecimentos")
    return { key: "businesses", id: parts[2] || "", editorKey };
  return {
    editorKey,
    key:
      (
        {
          financeiro: "invoices",
          comercial: "advertisements",
          "novo-anuncio": "onboarding",
          cadastro: "businesses",
          avaliacoes: "reviews",
        } as Record<string, string>
      )[parts[1]] || "dashboard",
    id: parts[1] === "cadastro" ? "novo" : "",
  };
};

export function Backoffice(props: Props) {
  const [route, setRoute] = useState(currentRoute);
  const [menuOpen, setMenuOpen] = useState(false);
  useEffect(() => {
    const change = () => setRoute(currentRoute());
    addEventListener("popstate", change);
    return () => removeEventListener("popstate", change);
  }, []);
  const navigate = (key: string, id?: any) => {
    if (!dispatchEvent(new Event("management-navigate", { cancelable: true })))
      return;
    history.pushState({}, "", routePath(key, id));
    setRoute(currentRoute());
    setMenuOpen(false);
    window.scrollTo(0, 0);
  };
  const resource = resourceByKey(route.key);
  const changed = (key: string, item: RecordData) => {
    if (key === "businesses") props.onBusinessCreated(mapBusiness(item as any));
    if (key === "categories") void refreshCategories();
  };
  return (
    <div className="management">
      {menuOpen && (
        <button
          className="mg-backdrop"
          aria-label="Fechar menu"
          onClick={() => setMenuOpen(false)}
        />
      )}
      <aside className={`mg-sidebar ${menuOpen ? "is-open" : ""}`}>
        <a
          className="mg-brand"
          href="/backoffice"
          onClick={(event) => {
            event.preventDefault();
            navigate("dashboard");
          }}
        >
          <BrandLogo className="w-full p-2" />
        </a>
        <nav aria-label="Gestão da aplicação">
          <button className={route.key === "faq" ? "selected" : ""} onClick={() => navigate("faq")}>Ajuda e FAQ</button>
          <button
            className={route.key === "dashboard" ? "selected" : ""}
            onClick={() => navigate("dashboard")}
          >
            <LayoutDashboard size={17} />
            Visão geral
          </button>
          <button className={route.key === "analytics" ? "selected" : ""} onClick={() => navigate("analytics")}>
            <BarChart3 size={17} />Analytics
            <ChevronRight size={14} />
          </button>
          <button className={route.key === "social-media" ? "selected" : ""} onClick={() => navigate("social-media")}>
            <Share2 size={17} />Mídias Sociais
            <span className="mg-nav-badge">Novo</span>
            <ChevronRight size={14} />
          </button>
          {[...new Set(resources.map((item) => item.group))].map((group) => (
            <div key={group}>
              <p className="mg-nav-group">{group}</p>
              {resources
                .filter((item) => item.group === group)
                .map((item) => (
                  <button
                    key={item.key}
                    className={route.key === item.key ? "selected" : ""}
                    onClick={() => navigate(item.key)}
                  >
                    {item.title}
                    <ChevronRight size={14} />
                  </button>
                ))}
            </div>
          ))}
        </nav>
        <div className="mg-sidebar-foot">
          <span>Backoffice {BACKOFFICE_VERSION}</span>
          <button onClick={props.onExit}>
            Ver guia público <ArrowUpRight size={16} />
          </button>
        </div>
      </aside>
      <div className="mg-workspace">
        <header className="mg-topbar">
          <div>
            <button
              className="mg-menu mg-icon"
              aria-label="Abrir menu"
              onClick={() => setMenuOpen(true)}
            >
              <Menu size={22} />
            </button>
            <span className="mg-breadcrumb">
              Gestão <span>/</span>{" "}
                {resource?.title || (route.key === "faq" ? "Ajuda e FAQ" : "") || (route.key === "analytics" ? "Analytics" : "") ||
                (route.key === "social-media" ? "Mídias Sociais" : "") ||
                (route.key === "onboarding"
                  ? "Novo anunciante"
                  : "Visão geral")}
            </span>
          </div>
          <div>
            <NotificationCenter />
            <span className="mg-user">
              {props.session.name || props.session.username}
              <small>
                {props.session.is_superuser
                  ? "Superadministrador"
                  : "Equipe de gestão"}
              </small>
            </span>
            <button
              className="mg-icon"
              aria-label="Sair da conta"
              onClick={props.onLogout}
            >
              <LogOut size={19} />
            </button>
          </div>
        </header>
        <main id="management-content" className={route.key === "analytics" ? "management-content-analytics" : undefined}>
          {route.key === "faq" && <Faq profile="team" superuser={!!props.session.is_superuser} />}
          {route.key === "analytics" && <AnalyticsDashboard key={route.id || "default"} />}
          {route.key === "social-media" && <SocialMediaHub />}
          {route.key === "dashboard" && (
            <Dashboard
              navigate={navigate}
              name={props.session.name || props.session.username}
            />
          )}
          {resource && (
            <ResourceManager
              key={resource.key}
              resource={resource}
              recordId={route.id}
              draftBusiness={route.draftBusiness}
              draftRoute={!!route.draft}
              editorKey={route.editorKey}
              onDraftAddress={(item) => {
                const path = draftAddress(item);
                if (location.pathname === path) return;
                history.replaceState(history.state, "", path + location.search + location.hash);
                setRoute({ ...currentRoute(), editorKey: route.editorKey });
              }}
              navigate={navigate}
              superuser={!!props.session.is_superuser}
              onChanged={changed}
            />
          )}
          {route.key === "onboarding" && (
            <AdvertiserOnboarding
              onCancel={() => navigate("businesses")}
              onComplete={(business) => {
                props.onBusinessCreated(business);
                navigate("businesses");
              }}
            />
          )}
          {!resource && !["dashboard", "onboarding", "analytics", "social-media"].includes(route.key) && (
            <div className="mg-empty">
              <h1>Módulo não encontrado</h1>
              <button onClick={() => navigate("dashboard")}>
                Voltar à visão geral
              </button>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

function Dashboard({
  navigate,
  name,
}: {
  navigate: (key: string, id?: any) => void;
  name: string;
}) {
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    setError("");
    setData(null);
    try {
      setData(await request<DashboardSummary>("/api/backoffice/dashboard-summary/"));
    } catch (error) {
      setError(errorMessage(error));
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  return (
    <>
      <div className="mg-page-heading">
        <div>
          <p className="mg-eyebrow">SEU PAINEL DE CONTROLE</p>
          <h1>Olá, {name.split(" ")[0]}.</h1>
          <p>Acompanhe o guia e cuide do que precisa de atenção.</p>
        </div>
        <button className="mg-primary" onClick={() => navigate("onboarding")}>
          <Plus size={18} />
          Novo anunciante
        </button>
      </div>
      {error && (
        <div className="mg-error" role="alert">
          {error}
          <button onClick={load}>Tentar novamente</button>
        </div>
      )}
      {!data && !error && <p role="status">Carregando visão geral…</p>}
      {data && (
        <>
          <div className="mg-stats">
            {[
              {
                label: "Empresas publicadas",
                value: data.published_businesses,
                detail: `${data.total_businesses} cadastros no guia`,
                key: "businesses",
              },
              {
                label: "Empresas pagas",
                value: data.paid_businesses,
                detail: "Planos e páginas personalizadas",
                key: "businesses",
              },
              {
                label: "A receber",
                value: money(
                  Number(data.open_amount),
                ),
                detail: `${data.open_count} cobranças em aberto`,
                key: "invoices",
              },
              {
                label: "Em atraso",
                value: money(
                  Number(data.overdue_amount),
                ),
                detail: `${data.overdue_count} cobranças vencidas`,
                key: "invoices",
              },
            ].map((item) => (
              <button
                key={item.label}
                className="mg-stat"
                onClick={() => navigate(item.key)}
              >
                <span>
                  {item.label}
                  <ArrowUpRight size={17} />
                </span>
                <strong>{item.value}</strong>
                <small>{item.detail}</small>
              </button>
            ))}
          </div>
          <div className="mg-dashboard-grid">
            <section className="mg-panel">
              <div className="mg-panel-heading">
                <h2>Precisa de atenção</h2>
                <button
                  className="mg-icon"
                  aria-label="Atualizar visão geral"
                  onClick={load}
                >
                  <RefreshCw size={17} />
                </button>
              </div>
              {[
                {
                  label: "Cadastros aguardando aprovação",
                  count: data.pending_businesses,
                  key: "businesses",
                },
                {
                  label: "Avaliações para moderar",
                  count: data.pending_reviews,
                  key: "reviews",
                },
                {
                  label: "Anúncios em revisão",
                  count: data.ads_in_review,
                  key: "advertisements",
                },
                {
                  label: "Cobranças vencidas",
                  count: data.overdue_count,
                  key: "invoices",
                },
              ].map((item) => (
                <button
                  className="mg-task"
                  key={item.key}
                  onClick={() => navigate(item.key)}
                >
                  <span>{item.label}</span>
                  <strong
                    className={item.count ? "mg-count attention" : "mg-count"}
                  >
                    {item.count}
                  </strong>
                  <ChevronRight size={17} />
                </button>
              ))}
            </section>
            <section className="mg-panel">
              <div className="mg-panel-heading">
                <h2>Rotinas frequentes</h2>
              </div>
              <div className="mg-quick-links">
                <button onClick={() => navigate("businesses")}>
                  <Building2 size={22} />
                  <strong>Liberar uma empresa</strong>
                  <span>
                    Editar cadastro, selecionar Pago e definir o subdomínio.
                  </span>
                </button>
                <button onClick={() => navigate("invoices", "novo")}>
                  <Plus size={22} />
                  <strong>Criar cobrança</strong>
                  <span>Escolher assinatura, valor e vencimento.</span>
                </button>
              </div>
            </section>
          </div>
          <section className="mg-panel">
            <div className="mg-panel-heading">
              <h2>Todos os módulos</h2>
              <span>{resources.length} áreas de gestão</span>
            </div>
            <div className="mg-module-grid">
              {resources.map((item) => (
                <button key={item.key} onClick={() => navigate(item.key)}>
                  <strong>
                    {item.title}
                    <ArrowUpRight size={16} />
                  </strong>
                  <span>{item.description}</span>
                </button>
              ))}
            </div>
          </section>
        </>
      )}
    </>
  );
}

function initialValues(resource: Resource, record?: RecordData): RecordData {
  return Object.fromEntries(
    resource.fields.map((field) => {
      let value =
        record?.[field.key] ??
        field.initial ??
        (field.type === "checkbox" ? false : "");
      if (resource.key === "advertisements" && field.key === "call_to_action" && !String(value).trim()) {
        value = field.initial;
      }
      if (resource.key === "advertisements" && !record && field.key === "starts_at") {
        const now = new Date();
        value = new Date(now.getTime() - now.getTimezoneOffset() * 60000)
          .toISOString()
          .slice(0, 10);
      }
      if (record && field.key === "images")
        value = (record.gallery_images ?? record.images ?? []).map(
          (item: any) => (typeof item === "string" ? item : item.image),
        );
      if (field.type === "gallery" && !Array.isArray(value)) value = [];
      if (record && field.key === "tags")
        value = record.tag_names ?? record.tags ?? [];
      if (field.type === "datetime-local" && value) {
        const date = new Date(value);
        value = new Date(date.getTime() - date.getTimezoneOffset() * 60000)
          .toISOString()
          .slice(0, 16);
      }
      return [field.key, value];
    }),
  );
}

function displayValue(
  field: Field | undefined,
  value: any,
  references: Record<string, RecordData[]>,
) {
  if (field?.resource) {
    const target = resourceByKey(field.resource)!;
    const lookup = (id: any) => {
      const row = references[field.resource!]?.find(
        (item) => String(item[field.valueKey || "id"]) === String(id),
      );
      return row ? row[target.labelKey] || `#${row.id}` : id ? `#${id}` : "—";
    };
    return Array.isArray(value) ? value.map(lookup).join(", ") : lookup(value);
  }
  if (field?.options)
    return (
      field.options.find(
        (option) => String(option[0]) === String(value),
      )?.[1] ?? value
    );
  if (typeof value === "boolean") return value ? "Sim" : "Não";
  if (field?.type === "money" || field?.key === "total") return money(value);
  if (field?.type?.startsWith("date") && value)
    return new Date(
      String(value).length === 10 ? `${value}T12:00:00` : value,
    ).toLocaleString(
      "pt-BR",
      field.type === "date"
        ? { dateStyle: "short" }
        : { dateStyle: "short", timeStyle: "short" },
    );
  return value === "" || value == null ? "—" : String(value);
}

function AdvertisementDraftStarter({ onCreated }: { onCreated: (item: RecordData) => void }) {
  const pending = useRef<Promise<RecordData> | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    pending.current ??= ensureCsrf().then(() => request<RecordData>(apiPath("advertisements", "iniciar"), { method: "POST" }));
    pending.current.then((draft) => { if (active) onCreated(draft); }, (reason) => {
      if (active) setError(errorMessage(reason));
    });
    return () => { active = false; };
  }, [onCreated, attempt]);
  return <div className="mg-panel" role="status">{error || "Criando rascunho…"}{error && (
    <button type="button" className="mg-secondary" onClick={() => {
      pending.current = null;
      setError("");
      setAttempt(attempt + 1);
    }}>Tentar novamente</button>
  )}</div>;
}

function ResourceManager({
  resource,
  recordId,
  draftBusiness,
  draftRoute,
  editorKey,
  onDraftAddress,
  navigate,
  superuser,
  onChanged,
}: {
  resource: Resource;
  recordId: string;
  draftBusiness?: string;
  draftRoute: boolean;
  editorKey: string;
  onDraftAddress: (item: RecordData) => void;
  navigate: (key: string, id?: any) => void;
  superuser: boolean;
  onChanged: (key: string, item: RecordData) => void;
}) {
  const [rows, setRows] = useState<RecordData[]>([]);
  const [references, setReferences] = useState<Record<string, RecordData[]>>(
    {},
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("");
  const [page, setPage] = useState(1);
  const [deleting, setDeleting] = useState<RecordData | null>(null);
  const [previewId, setPreviewId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const canWrite = !resource.privileged || superuser;
  const preview = rows.find((row) => row.id === previewId);
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const dependencies = [
        ...new Set(
          resource.fields.map((field) => field.resource).filter(Boolean),
        ),
      ] as string[];
      const values = await Promise.all([
        request<RecordData[]>(apiPath(resource.key)),
        ...dependencies.map((key) => request<RecordData[]>(apiPath(key))),
      ]);
      setRows(values[0]);
      setReferences(
        Object.fromEntries(
          dependencies.map((key, index) => [key, values[index + 1]]),
        ),
      );
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setLoading(false);
    }
  }, [resource]);
  useEffect(() => {
    void load();
  }, [load]);
  const record = rows.find(
    (item) => (draftRoute ? item.route_uuid : String(item[resource.lookup || "id"])) === recordId,
  );
  const filtered = useMemo(
    () =>
      rows.filter(
        (item) =>
          (!filter || String(visibleStatus(resource, item)) === filter) &&
          (!search ||
            resource.columns
              .map((key) =>
                displayValue(
                  resource.fields.find((field) => field.key === key),
                  key === resource.filter
                    ? visibleStatus(resource, item)
                    : item[key],
                  references,
                ),
              )
              .join(" ")
              .toLocaleLowerCase("pt-BR")
              .includes(search.toLocaleLowerCase("pt-BR"))),
      ),
    [rows, filter, search, resource, references],
  );
  const filterField = resource.fields.find(
    (field) => field.key === resource.filter,
  );
  const options = filterField?.options ?? [
    ["true", "Sim"],
    ["false", "Não"],
  ];
  const pages = Math.max(1, Math.ceil(filtered.length / 20));
  const currentPage = Math.min(page, pages);
  const label = (key: string) =>
    resource.fields.find((field) => field.key === key)?.label ??
    (
      { total: "Total", business_name: "Estabelecimento" } as Record<
        string,
        string
      >
    )[key] ??
    key;
  const value = (row: RecordData, key: string) =>
    displayValue(
      resource.fields.find((field) => field.key === key) ?? { key, label: key },
      key === resource.filter ? visibleStatus(resource, row) : row[key],
      references,
    );
  const exportCsv = () => {
    const escape = (value: any) => {
      let text = String(value ?? "");
      if (/^[\s]*[=+\-@]/.test(text)) text = `'${text}`;
      return `"${text.replace(/"/g, '""')}"`;
    };
    const contents = [
      resource.columns.map(label),
      ...filtered.map((row) => resource.columns.map((key) => value(row, key))),
    ]
      .map((row) => row.map(escape).join(";"))
      .join("\r\n");
    const url = URL.createObjectURL(
      new Blob(["\uFEFF", contents], { type: "text/csv;charset=utf-8" }),
    );
    const link = document.createElement("a");
    link.href = url;
    link.download = `${resource.key}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  };
  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    setError("");
    try {
      await ensureCsrf();
      await request(apiPath(resource.key, deleting[resource.lookup || "id"]), {
        method: "DELETE",
      });
      setRows((rows) => rows.filter((item) => item.id !== deleting.id));
      onChanged(resource.key, { ...deleting, status: "inactive" });
      setDeleting(null);
      setMessage("Cadastro excluído.");
    } catch (error) {
      setError(errorMessage(error));
      setDeleting(null);
    } finally {
      setBusy(false);
    }
  };
  if (recordId && !loading && !error) {
    if (resource.key === "advertisements" && recordId === "novo")
      return <AdvertisementDraftStarter onCreated={(item) => {
        setRows((rows) => [item, ...rows.filter((row) => row.id !== item.id)]);
        onDraftAddress(item);
      }} />;
    if ((recordId !== "novo" && !record) || (draftRoute && record?.status !== "draft") || (draftBusiness && record?.business_route_uuid !== draftBusiness))
      return (
        <div className="mg-empty">
          <h1>Cadastro não encontrado</h1>
          <button onClick={() => navigate(resource.key)}>Voltar à lista</button>
        </div>
      );
    return (
      <RecordEditor
        key={editorKey}
        resource={resource}
        record={record}
        resumeDraft={draftRoute || (resource.key === "advertisements" && record?.business === null)}
        chooseBusiness={draftRoute ? !draftBusiness : !record?.business}
        resourceRows={rows}
        references={references}
        superuser={superuser}
        onCancel={() => navigate(resource.key)}
        onDraftSaved={(item) => {
          setRows((rows) => rows.some((row) => row.id === item.id)
            ? rows.map((row) => row.id === item.id ? item : row)
            : [item, ...rows]);
          onChanged(resource.key, item);
          onDraftAddress(item);
        }}
        onSaved={(item) => {
          setRows((rows) =>
            rows.some((row) => row.id === item.id)
              ? rows.map((row) => (row.id === item.id ? item : row))
              : [item, ...rows],
          );
          onChanged(resource.key, item);
          setMessage("Cadastro salvo com sucesso.");
          navigate(resource.key);
        }}
      />
    );
  }
  return (
    <>
      <div className="mg-page-heading">
        <div>
          <p className="mg-eyebrow">{resource.group}</p>
          <h1>{resource.title}</h1>
          <p>{resource.description}</p>
        </div>
        {canWrite && (
          <button
            className="mg-primary"
            onClick={() => {
              setMessage("");
              navigate(resource.key, "novo");
            }}
          >
            <Plus size={18} />
            {newLabel(resource)}
          </button>
        )}
      </div>
      {message && (
        <div className="mg-success" role="status">
          <Check size={18} />
          {message}
          <button aria-label="Fechar aviso" onClick={() => setMessage("")}>
            <X size={16} />
          </button>
        </div>
      )}
      {error && (
        <div role="alert" className="mg-error">
          {error}
          <button onClick={load}>Tentar novamente</button>
        </div>
      )}
      <section className="mg-panel">
        <div className="mg-toolbar">
          <label className="mg-search">
            <Search size={18} />
            <input
              aria-label="Pesquisar cadastros"
              placeholder={`Pesquisar ${resource.title.toLowerCase()}…`}
              value={search}
              onChange={(event) => {
                setSearch(event.target.value);
                setPage(1);
              }}
            />
          </label>
          {resource.filter && (
            <label className="mg-filter">
              {filterField?.label}
              <select
                aria-label={filterField?.label}
                id={
                  resource.key === "businesses"
                    ? "backoffice-status-filter"
                    : undefined
                }
                value={filter}
                onChange={(event) => {
                  setFilter(event.target.value);
                  setPage(1);
                }}
              >
                <option value="">Todas</option>
                {options.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            className="mg-secondary"
            onClick={exportCsv}
            disabled={loading || !!error}
          >
            <Download size={16} />
            Exportar
          </button>
          <button
            className="mg-icon"
            aria-label="Atualizar lista"
            onClick={load}
          >
            <RefreshCw size={18} />
          </button>
        </div>
        {loading ? (
          <div className="mg-empty" role="status">
            Carregando cadastros…
          </div>
        ) : error ? (
          <div className="mg-empty">A lista não pôde ser atualizada.</div>
        ) : !filtered.length ? (
          <div className="mg-empty">
            <Search size={30} />
            <h2>
              {rows.length
                ? "Nenhum resultado encontrado"
                : "Nenhum cadastro ainda"}
            </h2>
            <p>
              {rows.length
                ? "Ajuste a pesquisa ou o filtro para encontrar o cadastro."
                : `Use ${newLabel(resource)} para começar.`}
            </p>
          </div>
        ) : (
          <>
            <div className="mg-table-wrap">
              <table>
                <thead>
                  <tr>
                    {resource.columns.map((key) => (
                      <th key={key}>{label(key)}</th>
                    ))}
                    <th>Ações</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered
                    .slice((currentPage - 1) * 20, currentPage * 20)
                    .map((row) => (
                      <tr key={row.id}>
                        {resource.columns.map((key, index) => (
                          <td key={key} data-label={label(key)}>
                            {index === 0 ? (
                              <button
                                className="mg-record-link"
                                onClick={() =>
                                  navigate(
                                    resource.key,
                                    row[resource.lookup || "id"],
                                  )
                                }
                              >
                                <span>{value(row, key)}</span>
                                {resource.key === "businesses" && (
                                  <small>
                                    {row.category_name || "Sem categoria"}
                                  </small>
                                )}
                              </button>
                            ) : key === resource.filter ||
                              key === "plan_type" ? (
                              <span
                                className={`mg-badge ${["active", "paid", "published", true].includes(row[key]) ? "positive" : ""}`}
                              >
                                {value(row, key)}
                              </span>
                            ) : (
                              value(row, key)
                            )}
                          </td>
                        ))}
                        <td data-label="Ações">
                          <div className="mg-row-actions">
                            {resource.key === "businesses" && (
                              <button onClick={() => setPreviewId(row.id)}>
                                Resumo
                              </button>
                            )}
                            <button
                              onClick={() =>
                                navigate(
                                  resource.key,
                                  row[resource.lookup || "id"],
                                )
                              }
                            >
                              {canWrite && !row.is_superuser
                                ? "Editar"
                                : "Consultar"}
                            </button>
                            {canWrite && !resource.noDelete && (
                              <button
                                className="mg-danger-link"
                                onClick={() => setDeleting(row)}
                              >
                                Excluir
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
            </div>
            <div className="mg-pagination">
              <span>
                {filtered.length} registro(s) · Página {currentPage} de {pages}
              </span>
              <div>
                <button
                  className="mg-icon"
                  aria-label="Página anterior"
                  disabled={currentPage <= 1}
                  onClick={() => setPage(currentPage - 1)}
                >
                  <ChevronLeft size={18} />
                </button>
                <button
                  className="mg-icon"
                  aria-label="Próxima página"
                  disabled={currentPage >= pages}
                  onClick={() => setPage(currentPage + 1)}
                >
                  <ChevronRight size={18} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>
      {preview && (
        <BusinessManagementModal
          business={mapBusiness(preview as any)}
          onClose={() => setPreviewId(null)}
          onEdit={() => {
            setPreviewId(null);
            navigate(resource.key, preview.slug);
          }}
          onDelete={async () => {
            setPreviewId(null);
            setDeleting(preview);
          }}
          onStatusChange={async (_, status) => {
            await ensureCsrf();
            const item = await request<RecordData>(
              apiPath("businesses", preview.slug),
              { method: "PATCH", body: JSON.stringify({ status }) },
            );
            setRows((rows) =>
              rows.map((row) => (row.id === item.id ? item : row)),
            );
            onChanged("businesses", item);
          }}
        />
      )}
      {deleting && (
        <div className="mg-modal">
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-heading"
            className="mg-confirm"
          >
            <h2 id="delete-heading">Excluir {resource.singular}?</h2>
            <p>
              <strong>
                {deleting[resource.labelKey] || `#${deleting.id}`}
              </strong>
            </p>
            <p>
              A exclusão é permanente e pode remover conteúdo vinculado. Para
              preservar o histórico, prefira desativar o cadastro quando essa
              opção estiver disponível.
            </p>
            <div className="mg-actions">
              <button
                className="mg-secondary"
                autoFocus
                disabled={busy}
                onClick={() => setDeleting(null)}
              >
                Cancelar
              </button>
              <button className="mg-danger" disabled={busy} onClick={remove}>
                {busy ? "Excluindo…" : "Excluir definitivamente"}
              </button>
            </div>
          </section>
        </div>
      )}
    </>
  );
}

function RecordEditor({
  resource,
  record,
  resumeDraft,
  chooseBusiness,
  resourceRows,
  references,
  superuser,
  onCancel,
  onDraftSaved,
  onSaved,
}: {
  resource: Resource;
  record?: RecordData;
  resumeDraft: boolean;
  chooseBusiness: boolean;
  resourceRows: RecordData[];
  references: Record<string, RecordData[]>;
  superuser: boolean;
  onCancel: () => void;
  onDraftSaved: (item: RecordData) => void;
  onSaved: (item: RecordData) => void;
}) {
  const [initial] = useState(() => initialValues(resource, record));
  const [form, setForm] = useState(initial);
  const [advertisementStatus, setAdvertisementStatus] = useState(String(initial.status || "draft"));
  const [indefinitePublication, setIndefinitePublication] = useState(!initial.ends_at);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const isNewAdvertisement = resource.key === "advertisements" && (!record || resumeDraft);
  const [autoDraftStatus, setAutoDraftStatus] = useState<"idle" | "saving" | "saved" | "error">("idle");
  const [autoDraftError, setAutoDraftError] = useState("");
  const autoDraftId = useRef<number | null>(resumeDraft ? record?.id : null);
  const editorOpen = useRef(true);
  useEffect(() => {
    editorOpen.current = true;
    return () => { editorOpen.current = false; };
  }, []);
  const autoDraftBusy = useRef(false);
  const autoDraftQueued = useRef(false);
  const autoDraftForm = useRef(form);
  const autoDraftTimer = useRef<number | undefined>(undefined);
  const autoDraftCallback = useRef(onDraftSaved);
  autoDraftForm.current = form;
  autoDraftCallback.current = onDraftSaved;
  const isEventCreation = resource.key === "events" && !record;
  const [eventStepIndex, setEventStepIndex] = useState(0);
  const [advertisementStep, setAdvertisementStep] = useState(chooseBusiness ? 0 : 1);
  const selectingBusiness = resource.key === "advertisements" && advertisementStep === 0 && !!form.business;
  const selectedBusiness = selectingBusiness
    ? references.businesses?.find((business) => String(business.id) === String(form.business))
    : undefined;
  const existingAds = selectedBusiness ? resourceRows.filter((ad) =>
    ad.id !== record?.id && ad.status !== "ended" && String(ad.business) === String(selectedBusiness.id)
  ) : [];
  const adLimit = selectedBusiness?.benefits?.max_ads;
  const limitReached = typeof adLimit === "number" && existingAds.length >= adLimit;
  const eventWizardSteps = [
    {
      title: "Sobre o evento",
      description: "Informe a descri\u00e7\u00e3o e quando ele acontece.",
      keys: ["title", "schedule_text", "starts_at", "ends_at", "description"],
    },
    {
      title: "Localiza\u00e7\u00e3o",
      description: "Adicione o local e o endere\u00e7o para ajudar o p\u00fablico a chegar.",
      keys: ["location", "postal_code", "street", "number", "complement", "neighborhood", "city", "state"],
    },
    {
      title: "Ingresso e reserva",
      description: "Se houver, informe onde as pessoas podem comprar ou reservar.",
      keys: ["action_label", "action_url"],
    },
    {
      title: "Imagens e publica\u00e7\u00e3o",
      description: "Escolha a capa, adicione fotos e defina se o evento ser\u00e1 publicado.",
      keys: ["image_url", "gallery_images", "is_published"],
    },
  ].map((step) => ({
    ...step,
    fields: step.keys
      .map((key) => resource.fields.find((field) => field.key === key))
      .filter((field): field is Field => !!field),
  }));
  const readonly = resource.privileged && (!superuser || record?.is_superuser);
  const dirty = JSON.stringify(form) !== JSON.stringify(initial) ||
    (resource.key === "advertisements" && advertisementStatus !== String(initial.status || "draft"));
  useEffect(() => {
    const warn = (event: Event) => {
      if (dirty && !(isNewAdvertisement && autoDraftStatus === "saved") && !saving && !confirm("Descartar as alterações não salvas?"))
        event.preventDefault();
    };
    addEventListener("management-navigate", warn);
    return () => removeEventListener("management-navigate", warn);
  }, [dirty, saving, isNewAdvertisement, autoDraftStatus]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => {
      if (dirty && !(isNewAdvertisement && autoDraftStatus === "saved")) {
        event.preventDefault();
        event.returnValue = "";
      }
    };
    addEventListener("beforeunload", warn);
    return () => removeEventListener("beforeunload", warn);
  }, [dirty, isNewAdvertisement, autoDraftStatus]);
  const change = (key: string, value: any) => {
    if (isNewAdvertisement) {
      setAutoDraftStatus("idle");
      setAutoDraftError("");
    }
    setForm((previous) => ({ ...previous, [key]: value }));
  };
  useEffect(() => {
    if (!isNewAdvertisement || advertisementStep === 0 || readonly || form === initial || !form.business || !String(form.title || "").trim()) return;
    autoDraftTimer.current = window.setTimeout(() => {
      autoDraftQueued.current = true;
      if (autoDraftBusy.current) return;
      void (async () => {
        autoDraftBusy.current = true;
        setAutoDraftStatus("saving");
        try {
          while (autoDraftQueued.current) {
            autoDraftQueued.current = false;
            setAutoDraftStatus("saving");
            const snapshot = autoDraftForm.current;
            if (!snapshot.business || !String(snapshot.title || "").trim()) break;
            const payload: RecordData = {};
            for (const field of resource.fields) {
              if (field.key === "media") {
                const media = snapshot.media?.[0];
                const isUploaded = media?.media_type === "image"
                  ? media.file_data?.startsWith("data:image/webp;base64,")
                  : media?.media_type === "video" && media.file_data?.startsWith("data:video/");
                if (isUploaded) payload.media = [media];
                else if (autoDraftId.current && Array.isArray(snapshot.media) && snapshot.media.length === 0) payload.media = [];
                continue;
              }
              if (field.privileged && !superuser) continue;
              let value = snapshot[field.key];
              if (field.type === "datetime-local" && value) value = new Date(value).toISOString();
              if (value === "" && field.nullable) value = null;
              payload[field.key] = value;
            }
            payload.status = "draft";
            await ensureCsrf();
            const savedDraft = await request<RecordData>(
              apiPath(resource.key, autoDraftId.current ?? undefined),
              { method: autoDraftId.current ? "PATCH" : "POST", body: JSON.stringify(payload) },
            );
            if (!editorOpen.current) return;
            autoDraftId.current = savedDraft.id;
            autoDraftCallback.current(savedDraft);
            setAutoDraftError("");
            setAutoDraftStatus("saved");
          }
        } catch (draftError) {
          setAutoDraftStatus("error");
          setAutoDraftError(errorMessage(draftError));
        } finally {
          autoDraftBusy.current = false;
        }
      })();
    }, 900);
    return () => {
      if (autoDraftTimer.current !== undefined) window.clearTimeout(autoDraftTimer.current);
    };
  }, [form, initial, isNewAdvertisement, advertisementStep, readonly, resource, superuser]);
  const moveEventStep = (index: number) => {
    setError("");
    setEventStepIndex(index);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const continueEventStep = () => {
    const current = eventWizardSteps[eventStepIndex];
    const missing = current.fields
      .filter((field) => field.required)
      .filter((field) => form[field.key] == null || String(form[field.key]).trim() === "");
    if (missing.length) {
      setError(`Preencha os campos obrigat\u00f3rios: ${missing.map((field) => field.label).join(", ")}.`);
      return;
    }
    moveEventStep(eventStepIndex + 1);
  };
  const continueAdvertisementStep = async () => {
    if (!form.business) {
      setError("Escolha o estabelecimento para continuar.");
      return;
    }
    setError("");
    if (resumeDraft && (String(record?.business ?? "") !== String(form.business) || !currentRoute().draftBusiness)) {
      setSaving(true);
      try {
        await ensureCsrf();
        const saved = await request<RecordData>(apiPath(resource.key, record!.id), {
          method: "PATCH", body: JSON.stringify({ business: form.business }),
        });
        if (!editorOpen.current) return;
        onDraftSaved(saved);
      } catch (reason) {
        setError(errorMessage(reason));
        return;
      } finally {
        setSaving(false);
      }
    }
    setAdvertisementStep(1);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
  const cancel = onCancel;
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (saving || uploading || readonly || autoDraftBusy.current) return;
    if (autoDraftTimer.current !== undefined) window.clearTimeout(autoDraftTimer.current);
    if (isEventCreation) {
      const missing = resource.fields.filter(
        (field) => field.required && (form[field.key] == null || String(form[field.key]).trim() === ""),
      );
      if (missing.length) {
        setError(`Preencha os campos obrigat\u00f3rios: ${missing.map((field) => field.label).join(", ")}.`);
        setEventStepIndex(0);
        return;
      }
    }
    if (resource.key === "advertisements") {
      const changedMedia = JSON.stringify(form.media) !== JSON.stringify(initial.media);
      if (!record || changedMedia) {
        const media = form.media?.[0];
        const validUpload = media?.media_type === "image"
          ? media.file_data?.startsWith("data:image/webp;base64,")
          : media?.media_type === "video" && media.file_data?.startsWith("data:video/");
        if (!validUpload || form.media.length !== 1) {
          setError("Envie uma foto ou um vídeo para o anúncio antes de salvar.");
          return;
        }
      }
    }
    setSaving(true);
    setError("");
    try {
      const payload: RecordData = {};
      for (const field of resource.fields) {
        if (
          (field.privileged && !superuser) ||
          (field.type === "password" && !form[field.key])
        )
          continue;
        if (
          record &&
          JSON.stringify(form[field.key]) === JSON.stringify(initial[field.key])
        )
          continue;
        let value = form[field.key];
        if (field.type === "datetime-local" && value)
          value = new Date(value).toISOString();
        if (value === "" && field.nullable) value = null;
        payload[field.key] = value;
      }
      if (resource.key === "advertisements") {
        payload.status = advertisementStatus;
        if (indefinitePublication) payload.ends_at = null;
      }
      if (resource.key === "businesses") {
        const limit = form.plan_type === "paid" ? 5 : 1;
        if (form.images.length > limit)
          throw new Error(
            `Este plano permite ${limit} imagem(ns). Remova as imagens extras da galeria antes de salvar.`,
          );
        if (form.images.some((value: string) => !value.trim()))
          throw new Error(
            "Envie uma imagem em cada espaço da galeria ou remova os espaços vazios.",
          );
        if (form.plan_type === "free")
          for (const key of [
            "public_subdomain",
            "meta_pixel_id",
            "google_analytics_id",
            "google_ads_id",
            "is_featured",
          ]) {
            if (form[key]) payload[key] = key === "is_featured" ? false : "";
          }
        else if (
          form.public_subdomain &&
          !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(form.public_subdomain)
        )
          throw new Error(
            "Subdomínio inválido. Use até 63 letras minúsculas, números e hífens, sem hífen no início ou fim.",
          );
      }
      await ensureCsrf();
      const currentId = record?.[resource.lookup || "id"] ?? autoDraftId.current ?? undefined;
      const item = await request<RecordData>(
        apiPath(resource.key, currentId),
        { method: currentId ? "PATCH" : "POST", body: JSON.stringify(payload) },
      );
      onSaved(item);
    } catch (error) {
      setError(errorMessage(error));
    } finally {
      setSaving(false);
    }
  };
  const grouped: { name: string; fields: Field[] }[] = [];
  resource.fields.forEach((field) => {
    if (field.section || !grouped.length)
      grouped.push({ name: field.section || "Dados do cadastro", fields: [] });
    grouped[grouped.length - 1].fields.push(field);
  });
  const fieldControl = (field: Field) => {
    const id = `manage-${field.key}`;
    const disabled =
      !!readonly ||
      (!!field.privileged && !superuser) ||
      (isNewAdvertisement && field.key === "starts_at") ||
      (resource.key === "businesses" &&
        form.plan_type !== "paid" &&
        [
          "public_subdomain",
          "meta_pixel_id",
          "google_analytics_id",
          "google_ads_id",
          "is_featured",
        ].includes(field.key));
    const common = {
      id,
      "aria-label": field.label,
      disabled,
      required: field.required,
      value: form[field.key] ?? "",
      onChange: (event: any) => change(field.key, event.target.value),
      maxLength: field.maxLength,
    };
    if (field.type === "checkbox")
      return (
        <label className="mg-checkbox" htmlFor={id}>
          <input
            id={id}
            type="checkbox"
            checked={!!form[field.key]}
            disabled={disabled}
            onChange={(event) => change(field.key, event.target.checked)}
          />
          <span>{field.label}</span>
        </label>
      );
    if (resource.key === "events" && field.key === "postal_code")
      return (
        <label className="block" htmlFor={id}>
          <span className="mb-1 block text-sm font-semibold">{field.label}</span>
          <input
            {...common}
            inputMode="numeric"
            autoComplete="postal-code"
            placeholder="00000-000"
            value={String(form[field.key] ?? "")}
            onChange={(event) => {
              const digits = event.target.value.replace(/\D/g, "").slice(0, 8);
              change(field.key, digits.length > 5 ? `${digits.slice(0, 5)}-${digits.slice(5)}` : digits);
            }}
            onBlur={async () => {
              const cep = String(form[field.key] ?? "").replace(/\D/g, "");
              if (cep.length !== 8) return;
              try {
                const response = await fetch(`https://viacep.com.br/ws/${cep}/json/`, { credentials: "omit" });
                if (!response.ok) throw new Error("Não foi possível consultar esse CEP.");
                const result = await response.json();
                if (result.erro) throw new Error("CEP não encontrado. Confira o número e tente novamente.");
                change("street", result.logradouro || "");
                change("neighborhood", result.bairro || "");
                change("city", result.localidade || "");
                change("state", result.uf || "");
              } catch (error) {
                setError(errorMessage(error));
              }
            }}
          />
          <span className="mt-1 block text-xs text-stone-500">Ao sair do campo, buscamos rua, bairro, cidade e UF pelo CEP.</span>
        </label>
      );
    if (resource.key === "events" && field.key === "image_url")
      return (
        <EventCoverInput
          id={id}
          value={form[field.key]}
          disabled={disabled}
          onChange={(value) => change(field.key, value)}
          onError={setError}
          onBusy={setUploading}
        />
      );
    if (resource.key === "events" && field.key === "gallery_images")
      return (
        <EventGalleryInput
          field={field}
          value={form[field.key]}
          disabled={disabled}
          onChange={(value) => change(field.key, value)}
          onError={setError}
          onBusy={setUploading}
        />
      );
    if (field.type === "image")
      return (
        <ImageInput
          id={id}
          value={form[field.key]}
          showUrl={resource.key !== "events" && resource.key !== "advertisements"}
          disabled={disabled}
          onChange={(value) => change(field.key, value)}
          onError={setError}
          onBusy={setUploading}
        />
      );
    if (field.type === "gallery" || field.type === "media")
      return (
        <MediaInput
          field={field}
          value={form[field.key]}
          disabled={disabled}
          onChange={(value) => change(field.key, value)}
          onError={setError}
          onBusy={setUploading}
        />
      );
    if (field.type === "textarea") return <textarea {...common} rows={4} />;
    if (field.type === "tags")
      return (
        <input
          {...common}
          value={(form[field.key] || []).join(", ")}
          onChange={(event) => change(field.key, event.target.value.split(","))}
          onBlur={() => change(field.key, parseTags(form[field.key].join(",")))}
          placeholder="Separe as tags por vírgula"
        />
      );
    if (field.resource) {
      const target = resourceByKey(field.resource)!;
      let options = references[field.resource] ?? [];
      if (field.key === "user")
        options = options.filter(
          (item) =>
            (!item.is_staff && !item.is_superuser) || item.id === form.user,
        );
      if (resource.key === "coupons")
        options = options.filter(
          (item) =>
            item.plan_type === "paid" ||
            item[field.valueKey || "id"] === form[field.key],
        );
      if (
        resource.key === "subscriptions" &&
        field.key === "business" &&
        form.advertiser
      ) {
        const owner = references.advertisers?.find(
          (item) => String(item.id) === String(form.advertiser),
        );
        options = options.filter(
          (item) =>
            owner?.businesses.includes(item.id) || item.id === form.business,
        );
      }
      if (
        resource.key === "subscriptions" &&
        field.key === "advertisement" &&
        form.business
      )
        options = options.filter(
          (item) => String(item.business) === String(form.business),
        );
      return (
        <>
          <select
            {...common}
            multiple={field.type === "multireference"}
            value={
              field.type === "multireference"
                ? (form[field.key] || []).map(String)
                : (form[field.key] ?? "")
            }
            onChange={(event) =>
              change(
                field.key,
                field.type === "multireference"
                  ? Array.from(event.target.selectedOptions, (option) =>
                      Number(option.value),
                    )
                  : event.target.value,
              )
            }
          >
            {field.type !== "multireference" && (
              <option value="">
                {field.required ? "Selecione…" : "Sem vínculo"}
              </option>
            )}
            {options.map((item) => (
              <option key={item.id} value={item[field.valueKey || "id"]}>
                {field.resource === "subscriptions"
                  ? `${item.business_name} · ${item.advertiser_name} · #${item.id}`
                  : item[target.labelKey] || `#${item.id}`}
              </option>
            ))}
          </select>
          {field.type === "multireference" && (
            <small>
              Use Ctrl ou Cmd para selecionar mais de um estabelecimento.
            </small>
          )}
        </>
      );
    }
    if (field.options)
      return (
        <select {...common}>
          {form[field.key] &&
            !field.options.some(
              (item) => String(item[0]) === String(form[field.key]),
            ) && <option value={form[field.key]}>Valor atual</option>}
          {field.options.map(([value, label]) => (
            <option value={value} key={value}>
              {label}
            </option>
          ))}
        </select>
      );
    return (
      <input
        {...common}
        type={field.type === "money" ? "number" : field.type || "text"}
        step={field.type === "money" ? "0.01" : undefined}
        min={["money", "number"].includes(field.type || "") ? 0 : undefined}
        autoComplete={field.type === "password" ? "new-password" : undefined}
        onChange={(event) =>
          change(
            field.key,
            field.key === "public_subdomain"
              ? event.target.value.trim().toLowerCase()
              : event.target.value,
          )
        }
      />
    );
  };
  const renderField = (field: Field) => (
    <div
      key={field.key}
      className={`mg-field ${["textarea", "gallery", "media"].includes(field.type || "") || (resource.key === "events" && ["image_url", "gallery_images"].includes(field.key)) ? "wide" : ""}`}
    >
      {field.type !== "checkbox" && (
        <label htmlFor={`manage-${field.key}`}>
          {field.label}
          {field.required && <span aria-hidden="true"> *</span>}
        </label>
      )}
      {fieldControl(field)}
      {field.hint && <small>{field.hint}</small>}
      {resource.key === "advertisements" && field.key === "short_description" && (
        <small className="advertisement-character-count" aria-live="polite">
          {String(form.short_description || "").length}/40 caracteres
        </small>
      )}
      {resource.key === "businesses" &&
        field.key === "public_subdomain" &&
        form.plan_type === "paid" &&
        form.public_subdomain && (
          <small className="mg-url">
            https://{form.public_subdomain}.guiacomararaquara.com.br
          </small>
        )}
      {resource.key === "businesses" &&
        field.key === "plan_type" &&
        form.plan_type === "free" &&
        initial.plan_type === "paid" && (
          <p className="mg-warning">
            Ao salvar como gratuito, o subdomÃ­nio, o destaque e as
            integraÃ§Ãµes de marketing serÃ£o desativados. A galeria
            deve ficar com uma imagem.
          </p>
        )}
    </div>
  );
  return (
    <form onSubmit={save} className="mg-editor">
      <button type="button" className="mg-back" onClick={cancel}>
        <ArrowLeft size={17} />
        Voltar para {resource.title.toLowerCase()}
      </button>
      <div className="mg-page-heading">
        <div>
          <p className="mg-eyebrow">{resource.title}</p>
          <h1>
            {record && !(isNewAdvertisement && !record.title)
              ? record[resource.labelKey] || `Editar ${resource.singular}`
              : newLabel(resource)}
          </h1>
          <p>
            {isEventCreation
              ? "Preencha os dados em etapas. No final, revise tudo antes de cadastrar."
              : readonly
              ? "Consulta do cadastro. Esta conta não permite alterações neste registro."
              : isNewAdvertisement
                ? "Escolha o estabelecimento e prepare o anúncio em duas etapas. O rascunho é salvo automaticamente."
                : "Confira os dados e salve as alterações."}
          </p>
        </div>
        {resource.key === "businesses" &&
          record?.public_subdomain &&
          record.status === "active" && (
            <a
              className="mg-secondary"
              href={`https://${record.public_subdomain}.guiacomararaquara.com.br`}
              target="_blank"
              rel="noreferrer"
            >
              Abrir página <ArrowUpRight size={16} />
            </a>
          )}
      </div>
      <fieldset disabled={saving || uploading} className="mg-editor-fields">
        {resource.key === "advertisements" && (
          <div className="advertisement-onboarding">
            <div className="advertisement-step-progress">
              <div><span>Etapa {advertisementStep + 1} de 2</span><strong>{advertisementStep === 0 ? "Estabelecimento" : "Conteúdo do anúncio"}</strong></div>
              <div className="event-wizard-progress-track" role="progressbar" aria-label="Etapas do cadastro do anúncio" aria-valuemin={0} aria-valuemax={2} aria-valuenow={advertisementStep + 1}><span style={{ width: `${(advertisementStep + 1) * 50}%` }} /></div>
            </div>
            {advertisementStep === 0 ? (
              <section className="mg-panel advertisement-step-one">
                <div className="mg-panel-heading"><div><h2>1. Escolha o estabelecimento</h2><p>O anúncio ficará vinculado a esta empresa.</p></div></div>
                <div className="mg-form-grid">{resource.fields.filter((field) => field.key === "business").map(renderField)}</div>
                {limitReached && (
                  <div className="advertisement-onboarding-tip" role="status">
                    <strong>{selectedBusiness?.name} já atingiu o limite do plano.</strong>
                    <p>{adLimit === 1 ? "O plano permite um anúncio por vez." : `O plano permite até ${adLimit} anúncios por vez.`} Para criar outro, encerre um dos anúncios abaixo ou escolha outro estabelecimento.</p>
                    <ul>{existingAds.map((ad) => (
                      <li key={ad.id}><a href={ad.status === "draft"
                        ? draftAddress(ad)
                        : routePath("advertisements", ad.id)}>
                        Abrir {ad.title || "rascunho sem título"}
                      </a></li>
                    ))}</ul>
                  </div>
                )}
                <div className="advertisement-onboarding-tip"><strong>Antes de continuar</strong><p>Confira se escolheu a empresa certa. Logomarca, capa, endereço e contatos vêm do cadastro do estabelecimento e são gerenciados por lá.</p></div>
              </section>
            ) : (
              <div className="advertisement-step-layout">
                <section className="mg-panel advertisement-step-two">
                  <div className="mg-panel-heading"><div><h2>2. Monte o anúncio</h2><p>Adicione o conteúdo e confira a prévia do card ao lado.</p></div></div>
                  <div className="mg-form-grid">
                    {grouped.flatMap((group) => group.fields.filter((field) => !["business", "media", "status", "ends_at"].includes(field.key))).map(renderField)}
                    <div className="mg-field advertisement-publication-end">
                      <span className="advertisement-publication-label">Fim da publicação</span>
                      <label className="mg-checkbox" htmlFor="advertisement-indefinite">
                        <input
                          id="advertisement-indefinite"
                          type="checkbox"
                          checked={indefinitePublication}
                          onChange={(event) => {
                            setIndefinitePublication(event.target.checked);
                            if (event.target.checked) change("ends_at", "");
                          }}
                        />
                        <span>Indeterminado</span>
                      </label>
                      {!indefinitePublication && resource.fields.filter((field) => field.key === "ends_at").map((field) => renderField({ ...field, required: true }))}
                    </div>
                  </div>
                </section>
                <aside className="advertisement-step-aside">
                  <div className="mg-panel advertisement-preview-panel">
                    <div className="advertisement-upload-container">
                      {resource.fields.filter((field) => field.key === "media").map((field) => <div key={field.key}>{fieldControl(field)}</div>)}
                    </div>
                    <div className="mg-panel-heading advertisement-card-preview-heading"><div><h3>Prévia do card</h3><span>O título do anúncio aparece no card</span></div></div>
                    <div className="advertisement-preview-container">
                      <AdvertisementCardPreview
                        businessRecord={references.businesses?.find((item) => String(item.id) === String(form.business))}
                        title={String(form.title || "Título do anúncio")}
                        shortDescription={String(form.short_description || "Chamada curta")}
                        description={String(form.description || "")}
                        callToAction={String(form.call_to_action || "")}
                        featured={!!form.is_featured}
                        media={form.media?.[0]}
                      />
                    </div>
                  </div>
                  <section className="mg-panel advertisement-onboarding-tips">
                    <div className="mg-panel-heading"><div><h2>Dicas para esta etapa</h2><span>Orientações rápidas para a equipe</span></div></div>
                    <ul>
                      <li><strong>Imagem:</strong> use uma foto nítida ou vídeo curto. A prévia mostra como a mídia ficará no card.</li>
                      <li><strong>Anúncio principal:</strong> define qual campanha atualiza o conteúdo público da empresa.</li>
                      <li><strong>Destaque:</strong> posiciona a empresa na área de destaques e depende de plano pago.</li>
                      <li><strong>Rascunho:</strong> depois de preencher o título, o sistema salva seu progresso automaticamente.</li>
                    </ul>
                  </section>
                </aside>
              </div>
            )}
          </div>
        )}
        {isEventCreation && (
          <div className="event-wizard">
            <div className="event-wizard-progress">
              <div>
                <span>Etapa {eventStepIndex + 1} de {eventWizardSteps.length + 1}</span>
                <strong>{eventStepIndex === eventWizardSteps.length ? "Revisar e cadastrar" : eventWizardSteps[eventStepIndex].title}</strong>
              </div>
              <div
                className="event-wizard-progress-track"
                role="progressbar"
                aria-label="Progresso do cadastro do evento"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={Math.round(((eventStepIndex + 1) / (eventWizardSteps.length + 1)) * 100)}
              >
                <span style={{ width: `${((eventStepIndex + 1) / (eventWizardSteps.length + 1)) * 100}%` }} />
              </div>
            </div>
            {eventStepIndex < eventWizardSteps.length ? (
              <section className="mg-panel event-wizard-step">
                <div className="mg-panel-heading">
                  <div>
                    <h2>{eventWizardSteps[eventStepIndex].title}</h2>
                    <p>{eventWizardSteps[eventStepIndex].description}</p>
                  </div>
                </div>
                <div className="mg-form-grid">
                  {eventWizardSteps[eventStepIndex].fields.map(renderField)}
                </div>
              </section>
            ) : (
              <div className="event-wizard-summary">
                <div className="mg-panel-heading">
                  <div>
                    <h2>Confira os dados do evento</h2>
                    <p>Revise cada parte antes de cadastrar. Você pode voltar para editar qualquer etapa.</p>
                  </div>
                </div>
                {eventWizardSteps.map((step, index) => (
                  <section className="event-summary-section" key={step.title}>
                    <div className="event-summary-heading">
                      <h3>{step.title}</h3>
                      <button type="button" onClick={() => moveEventStep(index)}>Editar</button>
                    </div>
                    <dl>
                      {step.fields.map((field) => {
                        const value = form[field.key];
                        return (
                          <div className="event-summary-row" key={field.key}>
                            <dt>{field.label}</dt>
                            <dd className={field.key === "description" ? "is-multiline" : ""}>
                              {field.key === "image_url" ? (
                                value ? <img className="event-summary-cover" src={value} alt="Capa do evento" /> : "Nenhuma capa selecionada"
                              ) : field.key === "gallery_images" ? (
                                Array.isArray(value) && value.length ? (
                                  <div className="event-summary-gallery">
                                    {value.map((image: string, imageIndex: number) => <img key={`${imageIndex}-${image.slice(0, 24)}`} src={image} alt={`Imagem adicional ${imageIndex + 1}`} />)}
                                  </div>
                                ) : "Nenhuma imagem adicional"
                              ) : field.type === "checkbox" ? (
                                value ? "Publicado" : "Rascunho"
                              ) : field.type === "datetime-local" && value ? (
                                new Date(value).toLocaleString("pt-BR")
                              ) : typeof value === "string" && value.trim() ? value : "N\u00e3o informado"}
                            </dd>
                          </div>
                        );
                      })}
                    </dl>
                  </section>
                ))}
              </div>
            )}
          </div>
        )}
        {!isEventCreation && resource.key !== "advertisements" && grouped.map((group) => (
          <section key={group.name} className="mg-panel">
            <div className="mg-panel-heading">
              <h2>{group.name}</h2>
            </div>
            <div className="mg-form-grid">
              {group.fields.map(renderField)}
            </div>
          </section>
        ))}
      </fieldset>
      {resource.key === "invoices" && (
        <p className="mg-total">
          Total da cobrança:{" "}
          <strong>
            {money(
              Number(form.amount) -
                Number(form.discount) +
                Number(form.late_fee),
            )}
          </strong>
        </p>
      )}
      {error && (
        <div className="mg-error" role="alert">
          {error}
        </div>
      )}
      <div className="mg-savebar">
        <span>
          {isNewAdvertisement && autoDraftError
            ? `Rascunho ainda não salvo: ${autoDraftError}`
            : isNewAdvertisement && autoDraftStatus === "saving"
              ? "Salvando rascunho automaticamente…"
              : isNewAdvertisement && autoDraftStatus === "saved"
                ? "Rascunho salvo automaticamente"
                : dirty
            ? "Alterações ainda não salvas"
            : record?.updated_at
              ? `Atualizado em ${new Date(record.updated_at).toLocaleString("pt-BR")}`
              : ""}
        </span>
        <div>
          <button
            type="button"
            className="mg-secondary"
            onClick={cancel}
            disabled={saving || uploading || autoDraftStatus === "saving"}
          >
            Cancelar
          </button>
          {resource.key === "advertisements" && (
            <label className="advertisement-status-control" htmlFor="advertisement-status">
              <span>Situação</span>
              <select
                id="advertisement-status"
                value={advertisementStatus}
                disabled={readonly || saving || uploading || autoDraftStatus === "saving"}
                onChange={(event) => setAdvertisementStatus(event.target.value)}
              >
                {resource.fields.find((field) => field.key === "status")?.options?.map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
          )}
          {isEventCreation && eventStepIndex > 0 && (
            <button
              type="button"
              className="mg-secondary"
              onClick={() => moveEventStep(eventStepIndex - 1)}
              disabled={saving || uploading || autoDraftStatus === "saving"}
            >
              Voltar
            </button>
          )}
          {resource.key === "advertisements" && advertisementStep > 0 && (
            <button
              type="button"
              className="mg-secondary"
              onClick={() => setAdvertisementStep(0)}
              disabled={saving || uploading || autoDraftStatus === "saving"}
            >
              Voltar
            </button>
          )}
          {resource.key === "advertisements" && advertisementStep === 0 ? (
            <button
              type="button"
              className="mg-primary"
              onClick={continueAdvertisementStep}
              disabled={saving || uploading || limitReached}
            >
              Continuar
            </button>
          ) : isEventCreation && eventStepIndex < eventWizardSteps.length ? (
            <button
              type="button"
              className="mg-primary"
              onClick={continueEventStep}
              disabled={saving || uploading || autoDraftStatus === "saving"}
            >
              Continuar
            </button>
          ) : !readonly && (
            <button
              type="submit"
              className="mg-primary"
              disabled={saving || uploading}
            >
              {saving
                ? isEventCreation ? "Cadastrando…" : "Salvando…"
                : uploading
                  ? "Processando imagem…"
                  : isEventCreation
                    ? "Cadastrar Evento"
                    : resource.key === "advertisements" ? "Salvar anúncio" : "Salvar cadastro"}
            </button>
          )}
        </div>
      </div>
    </form>
  );
}

function ImageInput({
  id,
  value,
  showUrl = true,
  disabled,
  onChange,
  onError,
  onBusy,
}: {
  id: string;
  value: string;
  showUrl?: boolean;
  disabled: boolean;
  onChange: (value: string) => void;
  onError: (error: string) => void;
  onBusy: (busy: boolean) => void;
}) {
  return (
    <div className="mg-image-input">
      {value && <img src={value} alt="Prévia da imagem" />}
      {showUrl && <input
        id={id}
        aria-label={id.startsWith("manage-") ? undefined : "Link da imagem"}
        placeholder="https://… ou envie um arquivo"
        disabled={disabled}
        type="text"
        inputMode="url"
        value={value?.startsWith("data:") ? "" : value || ""}
        onChange={(event) => onChange(event.target.value)}
      />}
      <label className="mg-file">
        <span>Enviar imagem</span>
        <input
          type="file"
          accept="image/*"
          disabled={disabled}
          onChange={async (event) => {
            const file = event.target.files?.[0];
            if (!file) return;
            onBusy(true);
            try {
              onChange(await optimizeImageFile(file));
            } catch (error) {
              onError(errorMessage(error));
            } finally {
              onBusy(false);
            }
          }}
        />
      </label>
      {value && (
        <button
          type="button"
          className="mg-danger-link"
          disabled={disabled}
          onClick={() => onChange("")}
        >
          Remover imagem
        </button>
      )}
    </div>
  );
}

function EventCoverInput({
  id,
  value,
  disabled,
  onChange,
  onError,
  onBusy,
}: {
  id: string;
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
  onError: (error: string) => void;
  onBusy: (busy: boolean) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  const upload = async (file?: File) => {
    if (!file || disabled) return;
    onBusy(true);
    try {
      onChange(await optimizeImageFile(file));
    } catch (error) {
      onError(errorMessage(error));
    } finally {
      onBusy(false);
      if (input.current) input.current.value = "";
    }
  };

  return (
    <div className={`event-cover-control ${dragging ? "is-dragging" : ""}`}>
      <div
        className={`event-cover-preview ${value ? "has-image" : "is-empty"}`}
        onDragEnter={(event) => {
          if (disabled || !event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          setDragging(true);
        }}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={(event) => {
          if (event.currentTarget.contains(event.relatedTarget as Node | null)) return;
          setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          if (!disabled) void upload(event.dataTransfer.files?.[0]);
        }}
      >
        {value ? (
          <img src={value} alt="Prévia da capa do evento" />
        ) : (
          <div className="event-cover-empty">
            <span><ImagePlus size={25} aria-hidden="true" /></span>
            <strong>Adicione a imagem principal</strong>
            <small>Arraste uma imagem para cá ou escolha um arquivo abaixo.</small>
          </div>
        )}
        {dragging && <div className="event-cover-drop-hint">Solte para usar esta capa</div>}
        {value && <span className="event-cover-badge">Capa do evento</span>}
      </div>
      <div className="event-cover-footer">
        <div className="event-cover-description">
          <strong>{value ? "Capa pronta" : "Nenhuma capa selecionada"}</strong>
          <span>Uma imagem horizontal ajuda a destacar o evento na agenda.</span>
        </div>
        <div className="event-cover-actions">
          <input
            ref={input}
            id={id}
            type="file"
            accept="image/png,image/jpeg,image/webp,image/gif"
            aria-label="Enviar capa do evento"
            disabled={disabled}
            onChange={(event) => void upload(event.target.files?.[0])}
            className="event-hidden-file"
          />
          <button
            type="button"
            className="event-upload-button"
            disabled={disabled}
            onClick={() => input.current?.click()}
          >
            {value ? <ImagePlus size={16} aria-hidden="true" /> : <Upload size={16} aria-hidden="true" />}
            {value ? "Trocar capa" : "Selecionar capa"}
          </button>
          {value && (
            <button
              type="button"
              className="event-remove-button"
              disabled={disabled}
              onClick={() => onChange("")}
            >
              <X size={15} aria-hidden="true" />
              Remover
            </button>
          )}
        </div>
      </div>
      <p className="event-upload-hint">PNG, JPG, WEBP ou GIF · até 10 MB · a imagem é otimizada automaticamente.</p>
    </div>
  );
}

function EventGalleryInput({
  field,
  value,
  disabled,
  onChange,
  onError,
  onBusy,
}: {
  field: Field;
  value: string[];
  disabled: boolean;
  onChange: (value: string[]) => void;
  onError: (error: string) => void;
  onBusy: (busy: boolean) => void;
}) {
  const images = Array.isArray(value) ? value : [];
  const limit = field.maxItems ?? 3;
  const fileInputs = useRef<Array<HTMLInputElement | null>>([]);
  const [draggingIndex, setDraggingIndex] = useState<number | null>(null);
  const [draggingAdd, setDraggingAdd] = useState(false);

  const uploadFiles = async (index: number, files: File[]) => {
    const selected = files.slice(0, Math.max(0, limit - index));
    if (!selected.length || disabled) return;
    onBusy(true);
    try {
      const next = [...images];
      for (let offset = 0; offset < selected.length; offset += 1) {
        next[index + offset] = await optimizeImageFile(selected[offset]);
      }
      onChange(next);
      if (files.length > selected.length) onError(`A galeria aceita atÃ© ${limit} imagens.`);
    } catch (error) {
      onError(errorMessage(error));
    } finally {
      onBusy(false);
      for (let offset = 0; offset < selected.length; offset += 1) {
        if (fileInputs.current[index + offset]) fileInputs.current[index + offset]!.value = "";
      }
    }
  };

  const upload = (index: number, file?: File) => {
    if (file) void uploadFiles(index, [file]);
  };

  const move = (index: number, direction: -1 | 1) => {
    const target = index + direction;
    if (target < 0 || target >= images.length) return;
    const next = [...images];
    [next[index], next[target]] = [next[target], next[index]];
    onChange(next);
  };

  return (
    <div className="event-gallery-control" id={`manage-${field.key}`}>
      <div className="event-gallery-heading">
        <span>{images.length} de {limit} imagens</span>
        <small>Fotos adicionais para complementar a capa.</small>
      </div>
      <div className="event-gallery-grid">
        {images.map((image, index) => (
          <article
            className={`event-gallery-card ${draggingIndex === index ? "is-dragging" : ""}`}
            key={`${index}-${image.slice(0, 24)}`}
            onDragEnter={(event) => {
              if (disabled || !event.dataTransfer.types.includes("Files")) return;
              event.preventDefault();
              setDraggingIndex(index);
            }}
            onDragOver={(event) => {
              event.preventDefault();
              if (!disabled) setDraggingIndex(index);
            }}
            onDragLeave={(event) => {
              if (event.currentTarget.contains(event.relatedTarget as Node | null)) return;
              setDraggingIndex(null);
            }}
            onDrop={(event) => {
              event.preventDefault();
              setDraggingIndex(null);
              if (!disabled) upload(index, event.dataTransfer.files?.[0]);
            }}
          >
            <img src={image} alt={`Prévia da imagem adicional ${index + 1}`} />
            <div className="event-gallery-card-footer">
              <strong>Imagem {index + 1}</strong>
              <div className="event-gallery-actions">
                <input
                  ref={(element) => { fileInputs.current[index] = element; }}
                  type="file"
                  accept="image/png,image/jpeg,image/webp,image/gif"
                  aria-label={`Trocar imagem adicional ${index + 1}`}
                  disabled={disabled}
                  onChange={(event) => void upload(index, event.target.files?.[0])}
                  className="event-hidden-file"
                />
                <button type="button" disabled={disabled || index === 0} aria-label={`Mover imagem ${index + 1} para cima`} onClick={() => move(index, -1)}>
                  <ArrowUp size={14} aria-hidden="true" />
                </button>
                <button type="button" disabled={disabled || index === images.length - 1} aria-label={`Mover imagem ${index + 1} para baixo`} onClick={() => move(index, 1)}>
                  <ArrowDown size={14} aria-hidden="true" />
                </button>
                <button type="button" disabled={disabled} aria-label={`Trocar imagem adicional ${index + 1}`} onClick={() => fileInputs.current[index]?.click()}>
                  <ImagePlus size={14} aria-hidden="true" />
                </button>
                <button type="button" className="is-remove" disabled={disabled} aria-label={`Remover imagem adicional ${index + 1}`} onClick={() => onChange(images.filter((_, itemIndex) => itemIndex !== index))}>
                  <X size={14} aria-hidden="true" />
                </button>
              </div>
            </div>
          </article>
        ))}
        {images.length < limit && (
          <div
            className={`event-gallery-add-card ${draggingAdd ? "is-dragging" : ""}`}
            onDragEnter={(event) => {
              if (disabled || !event.dataTransfer.types.includes("Files")) return;
              event.preventDefault();
              setDraggingAdd(true);
            }}
            onDragOver={(event) => {
              event.preventDefault();
              if (!disabled) setDraggingAdd(true);
            }}
            onDragLeave={(event) => {
              if (event.currentTarget.contains(event.relatedTarget as Node | null)) return;
              setDraggingAdd(false);
            }}
            onDrop={(event) => {
              event.preventDefault();
              setDraggingAdd(false);
              if (!disabled) void uploadFiles(images.length, Array.from(event.dataTransfer.files ?? []));
            }}
          >
            <input
              ref={(element) => { fileInputs.current[images.length] = element; }}
              type="file"
              multiple
              accept="image/png,image/jpeg,image/webp,image/gif"
              aria-label="Adicionar imagem à galeria"
              disabled={disabled}
              onChange={(event) => void uploadFiles(images.length, Array.from(event.target.files ?? []))}
              className="event-hidden-file"
            />
            <button type="button" disabled={disabled} onClick={() => fileInputs.current[images.length]?.click()}>
              <span><ImagePlus size={19} aria-hidden="true" /></span>
              <strong>Adicionar imagem</strong>
              <small>Opcional · até {limit - images.length} restante(s)</small>
            </button>
          </div>
        )}
      </div>
      <p className="event-upload-hint">Use imagens nítidas; elas aparecem após a capa. Até 10 MB por arquivo.</p>
    </div>
  );
}

function MediaInput({
  field,
  value,
  disabled,
  onChange,
  onError,
  onBusy,
}: {
  field: Field;
  value: any[];
  disabled: boolean;
  onChange: (value: any[]) => void;
  onError: (error: string) => void;
  onBusy: (busy: boolean) => void;
}) {
  const media = field.type === "media";
  const [feedback, setFeedback] = useState("");
  const [reading, setReading] = useState(false);
  const upload = async (file: File, index: number) => {
    setReading(true);
    onBusy(true);
    setFeedback("Preparando arquivo…");
    try {
      const photo = file.type.startsWith("image/");
      let data: string;
      if (photo) {
        data = await optimizeImageFile(file);
      } else {
        if (!["video/mp4", "video/webm"].includes(file.type)) throw new Error("Escolha uma foto ou um vídeo MP4 ou WebM.");
        if (file.size > 8 * 1024 * 1024) throw new Error("O vídeo deve ter até 8 MB.");
        data = await new Promise<string>((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(String(reader.result));
          reader.onerror = () => reject(new Error("Não foi possível ler o vídeo."));
          reader.readAsDataURL(file);
        });
      }
      const next = [...value];
      next[index] = { alt_text: "", caption: "", order: index, ...value[index], media_type: photo ? "image" : "video", file_data: data };
      onChange(next);
      setFeedback("");
    } catch (reason) {
      setFeedback(errorMessage(reason));
    } finally {
      onBusy(false);
      setReading(false);
    }
  };
  const change = (index: number, update: any) =>
    onChange(
      value.map((item, position) => (position === index ? update : item)),
    );
  return (
    <div className="mg-gallery" id={`manage-${field.key}`}>
      {(media && !value.length ? [null] : value).map((item, index) => (
        <div className="mg-gallery-item" key={index}>
          {media && <label className="ad-upload-picker">
            <Upload size={22} aria-hidden="true" />
            <span>
              <strong>{item?.file_data ? "Trocar foto ou vídeo" : "Escolher foto ou vídeo"}</strong>
              <small id={`ad-upload-help-${index}`}>Foto até 10 MB · Convertida em WebP até 1280 px<br />Vídeo MP4 ou WebM até 8 MB</small>
            </span>
            <input type="file" accept="image/*,video/mp4,video/webm" disabled={disabled || reading}
              aria-label={item?.file_data ? "Trocar foto ou vídeo do anúncio" : "Escolher foto ou vídeo do anúncio"}
              aria-describedby={`ad-upload-help-${index}`}
              onChange={(event) => {
                const file = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                if (file) void upload(file, index);
              }} />
          </label>}
          {item != null && <>
          <div className="mg-gallery-header">
            {!media && <strong>Imagem {index + 1}</strong>}
            <div>
              {!media && <button
                type="button"
                disabled={disabled || index === 0}
                onClick={() => {
                  const items = [...value];
                  [items[index - 1], items[index]] = [
                    items[index],
                    items[index - 1],
                  ];
                  onChange(items);
                }}
              >
                Mover acima
              </button>}
              <button
                type="button"
                className="mg-danger-link"
                disabled={disabled || reading}
                onClick={() => {
                  setFeedback("");
                  onChange(value.filter((_, position) => position !== index));
                }}
              >
                Remover
              </button>
            </div>
          </div>
          {!media && (
            <ImageInput
              id={`${field.key}-${index}`}
              showUrl
              disabled={disabled}
              value={item}
              onChange={(value) => change(index, value)}
              onError={onError}
              onBusy={onBusy}
            />
          )}
          {media && (
            <details className="ad-upload-details">
              <summary>Texto alternativo e legenda</summary>
              <label>
                Texto alternativo
                <input
                  disabled={disabled || reading}
                  value={item.alt_text || ""}
                  onChange={(event) =>
                    change(index, { ...item, alt_text: event.target.value })
                  }
                />
              </label>
              <label>
                Legenda
                <input
                  disabled={disabled || reading}
                  value={item.caption || ""}
                  onChange={(event) =>
                    change(index, { ...item, caption: event.target.value })
                  }
                />
              </label>
            </details>
          )}
          </>}
        </div>
      ))}
      {media && feedback && <small role="status">{feedback}</small>}
      {!media && value.length < (field.maxItems ?? 10) && (
        <button type="button" className="mg-secondary" disabled={disabled} onClick={() => onChange([...value, ""])}><Plus size={16} />Adicionar imagem</button>
      )}
    </div>
  );
}

function AdvertisementCardPreview({
  businessRecord,
  title,
  shortDescription,
  description,
  callToAction,
  featured,
  media,
}: {
  businessRecord?: RecordData;
  title: string;
  shortDescription: string;
  description: string;
  callToAction: string;
  featured: boolean;
  media?: { media_type?: string; file_data?: string };
}) {
  const source = media?.file_data || "";
  const base: Business = businessRecord ? mapBusiness(businessRecord as any) : {
    id: "advertisement-preview",
    name: "Nome do estabelecimento",
    description: "",
    category: "",
    address: "",
    neighborhood: "Araraquara",
    phone: "",
    whatsapp: "",
    rating: 0,
    reviewsCount: 0,
    image: "",
    isFeatured: false,
    hours: "",
    tags: [],
  };
  const previewBusiness: Business = {
    ...base,
    id: "advertisement-preview",
    slug: undefined,
    description: "",
    images: media?.media_type === "image" && source ? [source] : base.images,
    isFeatured: featured,
  };
  return (
    <aside className="advertisement-preview" aria-label="Prévia do card como aparece na página inicial">
      <div className="advertisement-preview-heading">
        <strong>Prévia do card da página inicial</strong>
        <span>Igual ao resultado do Guia</span>
      </div>
      <div className="advertisement-index-card">
        <BusinessCard business={previewBusiness} onOpenDetails={() => undefined} preview previewTitle={title} previewShortDescription={shortDescription} previewDescription={description} previewCallToAction={callToAction} previewVideo={media?.media_type === "video" ? source : undefined} />
      </div>
    </aside>
  );
}
