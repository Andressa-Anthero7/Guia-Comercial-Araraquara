import { ChevronLeft, ChevronRight } from "lucide-react";

export function AdvertiserPagination({ page, total, onChange }: { page: number; total: number; onChange: (page: number) => void }) {
  if (total < 2) return null;
  const pages = Array.from(new Set([1, page - 1, page, page + 1, total].filter(value => value >= 1 && value <= total))).sort((a,b) => a-b);
  const buttonClass = "flex h-11 min-w-11 items-center justify-center rounded-lg border px-3 text-sm font-semibold disabled:opacity-40 disabled:cursor-not-allowed";
  return <nav aria-label="Páginas de anunciantes" className="mt-6 flex flex-wrap items-center justify-center gap-2">
    <button type="button" aria-label="Página anterior" disabled={page === 1} onClick={() => onChange(page - 1)} className={buttonClass + " border-stone-200 bg-white"}><ChevronLeft size={18} /></button>
    <span className="text-sm text-stone-600 sm:hidden">{page} de {total}</span>
    <div className="hidden items-center gap-2 sm:flex">
      {pages.map((value,index) => <span key={value} className="flex items-center gap-2">
        {index > 0 && value - pages[index-1] > 1 && <span aria-hidden="true" className="px-1 text-stone-400">…</span>}
        <button type="button" aria-label={`Página ${value}`} aria-current={value === page ? "page" : undefined} onClick={() => onChange(value)} className={buttonClass + (value === page ? " border-amber-500 bg-amber-400 text-stone-950" : " border-stone-200 bg-white")}>{value}</button>
      </span>)}
    </div>
    <button type="button" aria-label="Próxima página" disabled={page === total} onClick={() => onChange(page + 1)} className={buttonClass + " border-stone-200 bg-white"}><ChevronRight size={18} /></button>
    <span role="status" className="sr-only">Página {page} de {total}</span>
  </nav>;
}
