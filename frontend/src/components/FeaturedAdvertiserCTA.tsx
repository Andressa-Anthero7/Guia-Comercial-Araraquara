import { ArrowUpRight, MessageCircle, Sparkles } from "lucide-react";

const salesWhatsAppUrl = `https://wa.me/5516988693803?text=${encodeURIComponent(
  "Olá! Quero anunciar meu negócio e saber como ser destaque no Guia Comercial Araraquara."
)}`;

export function FeaturedAdvertiserCTA() {
  return (
    <aside className="mt-4 flex flex-col gap-3 rounded-2xl border border-amber-300/80 bg-gradient-to-r from-amber-50 via-[#fff9e8] to-amber-100 p-4 shadow-sm sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:py-5" aria-label="Anuncie em destaque">
      <div className="flex min-w-0 items-start gap-3">
        <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-amber-300 bg-white/80 text-amber-700 shadow-sm">
          <Sparkles size={18} aria-hidden="true" />
        </span>
        <div>
          <p className="text-[10px] font-extrabold uppercase tracking-[0.16em] text-amber-800">Anuncie no Guia</p>
          <h3 className="mt-0.5 font-display text-base font-bold leading-snug text-stone-900 sm:text-lg">Sua empresa pode ser o próximo destaque</h3>
          <p className="mt-1 text-xs leading-relaxed text-stone-600 sm:text-sm">Converse com nossa equipe e conheça as opções para anunciar com mais visibilidade.</p>
        </div>
      </div>
      <a
        href={salesWhatsAppUrl}
        target="_blank"
        rel="noopener noreferrer"
        className="gca-featured-cta-pulse inline-flex min-h-11 shrink-0 items-center justify-center gap-2 rounded-xl bg-amber-400 px-4 py-2.5 text-sm font-bold text-stone-950 shadow-sm transition-colors hover:bg-amber-300 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-700 sm:ml-4"
        aria-label="Falar com a equipe sobre anunciar em destaque pelo WhatsApp"
      >
        <MessageCircle size={17} aria-hidden="true" />
        Quero ser Destaque
        <ArrowUpRight size={15} aria-hidden="true" />
      </a>
    </aside>
  );
}
