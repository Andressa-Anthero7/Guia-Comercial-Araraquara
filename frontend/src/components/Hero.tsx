import { useEffect, useRef, useState } from "react";
import { Search, MapPin, Navigation, X } from "lucide-react";
import { NEIGHBORHOODS } from "../data";

interface HeroProps {
  searchQuery: string;
  setSearchQuery: (query: string) => void;
  selectedNeighborhood: string;
  setSelectedNeighborhood: (neighborhood: string) => void;
  isReady: boolean;
}

export function Hero({
  searchQuery,
  setSearchQuery,
  selectedNeighborhood,
  setSelectedNeighborhood,
  isReady,
}: HeroProps) {
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [isCompact, setIsCompact] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const searchOpen = isSearchOpen || Boolean(searchQuery);

  useEffect(() => {
    if (searchOpen) searchRef.current?.focus({ preventScroll: true });
  }, [searchOpen]);

  useEffect(() => {
    if (!isReady) return;
    const timer = window.setTimeout(() => setIsCompact(true), 4500);
    return () => window.clearTimeout(timer);
  }, [isReady]);

  return (
    <section id="directory-hero" className="gca-hero relative isolate overflow-hidden text-white">
      <div className="gca-hero-orb gca-hero-orb-one" aria-hidden="true" />
      <div className="gca-hero-orb gca-hero-orb-two" aria-hidden="true" />
      <div className={`relative mx-auto max-w-7xl px-4 transition-[padding] duration-700 sm:px-6 lg:px-8 ${isCompact ? "py-2 sm:py-3 lg:py-4" : "py-3 sm:py-5 lg:py-6"}`}>
        <div className="max-w-3xl">
          <p className={`overflow-hidden text-[9px] font-bold uppercase tracking-[0.18em] text-amber-300 transition-all duration-700 sm:text-[10px] ${isCompact ? "mb-0 max-h-0 opacity-0" : "mb-1 max-h-5 opacity-100 sm:mb-1.5"}`}>
            <span className="h-px w-6 bg-amber-300" /> Guia local · Araraquara, SP
          </p>
          <h1 className={`max-w-2xl font-display font-semibold leading-tight tracking-tight transition-all duration-700 ${isCompact ? "text-sm text-slate-200 sm:text-lg" : "text-[1.45rem] sm:text-3xl lg:text-[2.2rem]"}`}>
            {isCompact ? "Pesquise ou role para explorar ↓" : <>O melhor da cidade, <span className="text-amber-300">perto de você.</span></>}
          </h1>
          <p className={`hidden max-w-xl text-xs leading-relaxed text-slate-300 transition-all duration-700 sm:block sm:text-sm ${isCompact ? "mt-0 max-h-0 overflow-hidden opacity-0" : "mt-1.5 max-h-8 opacity-100"}`}>
            Encontre lugares, serviços e negócios que fazem parte de Araraquara.
          </p>
        </div>

        <div className="gca-search-panel mt-2.5 max-w-3xl rounded-2xl p-1.5 sm:mt-3 sm:p-2">
          <div className={`grid items-center gap-2 ${searchOpen ? "grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[1fr_220px]" : "grid-cols-[auto_minmax(0,1fr)] sm:grid-cols-[1fr_220px]"}`}>
              <button
                type="button"
                id="directory-search-button"
                aria-label="Pesquisar anunciantes"
                title="Pesquisar"
                onClick={() => setIsSearchOpen(true)}
                className={`${searchOpen ? "hidden" : "flex"} h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:border-amber-400 hover:text-amber-800 sm:hidden`}
              >
                <Search className="h-5 w-5" aria-hidden="true" />
              </button>

              <label className={`${searchOpen ? "block" : "hidden"} relative sm:block`}>
                <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  aria-label="Buscar empresas, produtos ou serviços"
                  placeholder="Pesquisar anunciantes, produtos ou servicos"
                  value={searchQuery}
                  onChange={(event) => setSearchQuery(event.target.value)}
                  className="h-11 sm:h-12 w-full rounded-xl border border-slate-200 bg-white pl-10 pr-3 text-sm font-medium text-slate-900 outline-none transition placeholder:text-slate-400 focus:border-amber-400 focus:ring-4 focus:ring-amber-100/60"
                  id="search-input"
                  ref={searchRef}
                />
              </label>

              <button
                type="button"
                aria-label="Fechar pesquisa"
                title="Fechar pesquisa"
                onClick={() => { setSearchQuery(""); setIsSearchOpen(false); }}
                className={`${searchOpen ? "flex" : "hidden"} h-10 w-10 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-500 hover:text-slate-900 sm:hidden`}
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>

              <label className={`relative block ${searchOpen ? "col-span-2" : "col-span-1"} sm:col-span-1`}>
                <MapPin className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
                <select
                  aria-label="Filtrar por bairro"
                  value={selectedNeighborhood}
                  onChange={(event) => setSelectedNeighborhood(event.target.value)}
                  className="h-11 sm:h-12 w-full appearance-none rounded-xl border border-slate-200 bg-white pl-10 pr-9 text-sm font-medium text-slate-900 outline-none transition focus:border-amber-400 focus:ring-4 focus:ring-amber-100/60"
                  id="neighborhood-select"
                >
                  <option value="">Todos os bairros</option>
                  {NEIGHBORHOODS.map((neighborhood) => (
                    <option key={neighborhood} value={neighborhood}>
                      {neighborhood}
                    </option>
                  ))}
                </select>
                <Navigation className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 rotate-90 text-slate-400" />
              </label>
          </div>
        </div>
      </div>
    </section>
  );
}
