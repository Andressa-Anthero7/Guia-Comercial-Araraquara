import { useEffect, useRef, useState } from "react";
import { ArrowDown, MapPin, Search, X } from "lucide-react";
import { NEIGHBORHOODS } from "../data";

interface StickySearchBarProps {
  searchQuery: string;
  setSearchQuery: (query: string) => void;
  selectedNeighborhood: string;
  setSelectedNeighborhood: (neighborhood: string) => void;
  isDirectoryPage: boolean;
}

const SEARCH_HELP_KEY = "gca-directory-search-help-seen-v1";

function hasSeenSearchHelp() {
  try { return sessionStorage.getItem(SEARCH_HELP_KEY) === "1"; }
  catch { return false; }
}

function rememberSearchHelp() {
  try { sessionStorage.setItem(SEARCH_HELP_KEY, "1"); }
  catch { /* Session storage may be unavailable in private browsing. */ }
}

function scrollToNextAdvertisers() {
  const heading = document.getElementById("regular-advertisers-title");
  const root = document.getElementById("comercios");
  const featuredBlock = root && [...root.children].find((child) => child.querySelector("[data-featured-carousel]"));
  const target = heading?.parentElement ?? featuredBlock?.nextElementSibling;
  if (target instanceof HTMLElement) target.scrollIntoView({ behavior: "smooth", block: "start" });
  else window.scrollBy({ top: Math.round(window.innerHeight * 0.8), behavior: "smooth" });
}

export function StickySearchBar({ searchQuery, setSearchQuery, selectedNeighborhood, setSelectedNeighborhood, isDirectoryPage }: StickySearchBarProps) {
  const searchRef = useRef<HTMLInputElement>(null);
  const [helpOpen, setHelpOpen] = useState(false);

  useEffect(() => {
    if (!isDirectoryPage || searchQuery.trim() || hasSeenSearchHelp()) {
      setHelpOpen(false);
      return;
    }

    let idleTimer = 0;
    const showHelp = () => {
      if (hasSeenSearchHelp() || searchRef.current === document.activeElement) return;
      if (document.querySelector('[aria-labelledby="cookie-title"]')) {
        idleTimer = window.setTimeout(showHelp, 10_000);
        return;
      }
      setHelpOpen(true);
      rememberSearchHelp();
    };
    idleTimer = window.setTimeout(showHelp, 60_000);
    // Also guide visitors who keep browsing without using the search field.
    const browsingTimer = window.setTimeout(showHelp, 60_000);
    const activityEvents: Array<keyof WindowEventMap> = ["pointerdown", "touchstart", "keydown", "scroll"];
    const resetIdleTimer = () => {
      window.clearTimeout(idleTimer);
      idleTimer = window.setTimeout(showHelp, 60_000);
    };
    activityEvents.forEach(event => window.addEventListener(event, resetIdleTimer, { passive: true }));
    return () => {
      window.clearTimeout(idleTimer);
      window.clearTimeout(browsingTimer);
      activityEvents.forEach(event => window.removeEventListener(event, resetIdleTimer));
    };
  }, [isDirectoryPage, searchQuery]);

  const dismissHelp = () => {
    setHelpOpen(false);
    rememberSearchHelp();
  };

  return (
    <div className="fixed inset-x-0 bottom-0 z-50 border-t border-slate-600/50 bg-[#153146]/95 px-3 pt-2.5 shadow-[0_-8px_28px_rgba(15,23,42,0.22)] backdrop-blur-xl sm:px-6 sm:pt-3" style={{ paddingBottom: "max(0.625rem, env(safe-area-inset-bottom))" }}>
      {helpOpen && isDirectoryPage && <div role="dialog" aria-label="Dica para encontrar anunciantes" className="absolute bottom-full left-3 right-3 z-[60] mb-3 rounded-2xl border border-amber-200 bg-white p-4 text-stone-800 shadow-2xl sm:left-1/2 sm:right-auto sm:w-[min(380px,calc(100vw-32px))] sm:-translate-x-1/2">
        <span className="absolute -bottom-1.5 left-1/2 h-3 w-3 -translate-x-1/2 rotate-45 border-b border-r border-amber-200 bg-white" aria-hidden="true" />
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-sm font-bold">Procurando algo no Guia?</p>
            <p className="mt-1 text-xs leading-relaxed text-stone-600">Pesquise aqui, arraste para o lado para ver os destaques ou para baixo para explorar mais anunciantes.</p>
          </div>
          <button type="button" onClick={dismissHelp} aria-label="Fechar dica de busca" className="-mr-2 -mt-2 flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-stone-500 hover:bg-stone-100"><X size={17} /></button>
        </div>
        <button type="button" onClick={() => { dismissHelp(); searchRef.current?.focus(); }} className="mt-3 inline-flex min-h-10 w-full items-center justify-center gap-2 rounded-xl bg-[#153146] px-3 py-2 text-sm font-bold text-white hover:bg-[#204761]">
          <Search size={15} aria-hidden="true" />Buscar agora
        </button>
      </div>}
      <p className="mx-auto mb-2 max-w-3xl text-center text-[10px] font-medium leading-tight text-white/90 sm:text-xs lg:hidden">
        {isDirectoryPage ? "Arraste para o lado e conhe\u00e7a nossos destaques; arraste para baixo e veja mais anunciantes." : "Buscar no guia para encontrar anunciantes."}
      </p>
      <div className="mx-auto flex w-full max-w-7xl flex-col gap-2 lg:flex-row lg:items-center lg:justify-between lg:gap-6">
        {isDirectoryPage && <div data-gca-desktop-scroll-guidance="true" className="gca-desktop-scroll-guidance hidden items-center justify-center gap-2 text-xs font-semibold leading-tight text-white/90 lg:order-2 lg:flex lg:max-w-[360px] lg:min-w-0 lg:flex-[0_1_360px] lg:justify-end lg:text-right">
          <span>{"Role a p\u00e1gina para baixo e veja mais anunciantes."}</span>
          <button type="button" aria-label="Ver os demais anunciantes" title="Ver os demais anunciantes" onClick={scrollToNextAdvertisers} className="gca-desktop-scroll-arrow inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-white hover:bg-white/15 focus-visible:outline focus-visible:outline-2 focus-visible:outline-amber-300">
            <ArrowDown size={16} aria-hidden="true" />
          </button>
        </div>}
      <div className="mx-auto grid w-full max-w-3xl grid-cols-[minmax(0,1fr)_minmax(112px,0.58fr)] gap-2 lg:order-1 lg:mx-0 lg:min-w-0 lg:flex-1">
        <label className="relative block">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
          <input
            ref={searchRef}
            type="search"
            aria-label="Pesquisar anunciantes"
            placeholder="Digite o que procura"
            value={searchQuery}
            onFocus={dismissHelp}
            onChange={(event) => {
              setSearchQuery(event.target.value);
              if (event.target.value.trim()) dismissHelp();
            }}
            className="gca-search-cta-pulse h-11 w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm font-medium text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-amber-400 focus:bg-white focus:ring-4 focus:ring-amber-100/60"
          />
        </label>
        <label className="relative block">
          <MapPin className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" aria-hidden="true" />
          <select
            aria-label="Filtrar por bairro"
            value={selectedNeighborhood}
            onChange={(event) => setSelectedNeighborhood(event.target.value)}
            className="h-11 w-full appearance-none rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-2 text-xs font-medium text-slate-700 outline-none transition focus:border-amber-400 focus:bg-white focus:ring-4 focus:ring-amber-100/60 sm:text-sm"
          >
            <option value="">Todos bairros</option>
            {NEIGHBORHOODS.map((neighborhood) => <option key={neighborhood} value={neighborhood}>{neighborhood}</option>)}
          </select>
        </label>
      </div>
      </div>
    </div>
  );
}
