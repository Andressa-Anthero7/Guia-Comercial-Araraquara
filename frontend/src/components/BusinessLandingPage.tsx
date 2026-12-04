import { ArrowLeft } from "lucide-react";
import { BrandLogo } from "./BrandLogo";
import { useEffect } from "react";
import { initializeMarketing } from "../utils/marketing";
import { COOKIE_CONSENT_EVENT } from "../utils/cookieConsent";
import { BusinessProfile, type BusinessProfileProps } from "./BusinessProfile";
import "./business-landing.css";

const GUIDE_URL = "https://guiacomararaquara.com.br";

export function BusinessLandingPage(props: BusinessProfileProps) {
  useEffect(() => {
    const startAllowedTags = () => initializeMarketing(props.business);
    startAllowedTags();
    window.addEventListener(COOKIE_CONSENT_EVENT, startAllowedTags);
    return () => window.removeEventListener(COOKIE_CONSENT_EVENT, startAllowedTags);
  }, [props.business]);
  return (
    <div className="premium-landing">
      <header className="premium-header">
        <div className="premium-header-inner">
          <a href={GUIDE_URL} className="flex min-w-0 items-center gap-2.5 text-sm font-bold text-stone-800">
            <BrandLogo className="w-28" />
          </a>
          <a href={GUIDE_URL} className="flex shrink-0 items-center gap-1.5 text-xs font-semibold text-stone-600 hover:text-amber-700 sm:text-sm"><ArrowLeft className="h-4 w-4" />Voltar ao guia</a>
        </div>
      </header>
      <main>
        <article aria-label={`Página de ${props.business.name}`}>
          <BusinessProfile key={props.business.id} {...props} presentation="page" />
        </article>
      </main>
      <footer className="premium-footer"><strong>{props.business.name}</strong><span>Comércio local. Novas conexões.</span><p>Encontre mais empresas e serviços no <a href={GUIDE_URL}>Guia Comercial Araraquara</a>.</p></footer>
    </div>
  );
}
