import { ArrowUpRight } from "lucide-react";
import { BrandLogo } from "./BrandLogo";

/** Fill only the last row: two columns on tablets, three on desktops. */
export function AdvertiserInvitations({ count, featured = false, onRegister }: {
  count: number; featured?: boolean; onRegister: () => void;
}) {
  if (!count) return null;
  const tablet = (2 - count % 2) % 2;
  const desktop = (3 - count % 3) % 3;
  return <>{Array.from({ length: Math.max(tablet, desktop) }, (_, index) => (
    <article
      key={index}
      aria-label={featured ? "Convite para anunciar em destaque" : "Convite para anunciar"}
      className={`hidden ${index < tablet ? "sm:flex" : "sm:hidden"} ${index < desktop ? "lg:flex" : "lg:hidden"} flex-col overflow-hidden rounded-lg border bg-white ${featured ? "border-amber-300" : "border-stone-200"}`}
    >
      <div className="relative isolate flex aspect-[4/3] flex-col items-center justify-center gap-4 overflow-hidden bg-[#0b2e53] p-6 text-center text-white">
        <div aria-hidden="true" className={`absolute -right-16 -top-16 -z-10 h-56 w-56 rounded-full border-[28px] ${featured ? "border-amber-400/25" : "border-white/10"}`} />
        <div aria-hidden="true" className="absolute -bottom-20 -left-12 -z-10 h-48 w-48 rounded-full bg-white/5" />
        <span className="text-[10px] font-semibold uppercase tracking-[0.2em] text-amber-300">Espaço para sua empresa</span>
        <div className="w-48 max-w-full rounded-xl bg-white px-4 py-3 shadow-sm">
          <BrandLogo />
        </div>
        <h3 className="max-w-xs font-display text-2xl font-bold leading-tight">{featured ? "Seu negócio em destaque aqui" : "Sua empresa aqui"}</h3>
        <span aria-hidden="true" className="h-1 w-10 rounded-full bg-amber-400" />
      </div>
      <div className="flex flex-1 flex-col gap-4 p-5">
        <p className="text-sm leading-relaxed text-stone-600">{featured
          ? "Ganhe visibilidade entre os destaques do Guia e apresente seu negócio a quem procura em Araraquara."
          : "Faça parte do comércio que movimenta Araraquara. Ajude novos clientes a encontrar sua empresa."}</p>
        <p className="text-xs text-stone-500">{featured ? "Cadastre sua empresa e conheça as opções de destaque com nossa equipe." : "Envie seu cadastro para análise da equipe do Guia."}</p>
        <button type="button" onClick={onRegister} className={`mt-auto flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 py-3 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-600 ${featured ? "bg-amber-400 text-stone-950 hover:bg-amber-300" : "bg-stone-900 text-white hover:bg-stone-700"}`}>
          {featured ? "Quero aparecer em destaque" : "Cadastrar minha empresa"}<ArrowUpRight size={16} aria-hidden="true" />
        </button>
      </div>
    </article>
  ))}</>;
}
