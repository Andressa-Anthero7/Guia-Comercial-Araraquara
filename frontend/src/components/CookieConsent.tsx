import { useEffect, useState } from "react";
import { request, ensureCsrf } from "../api";
import { clearCookieConsent, setCookieConsent, storedCookieConsent, type CookieConsentValue } from "../utils/cookieConsent";

type ConsentResponse = { consent: CookieConsentValue | null };

export function CookieConsent() {
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);
  const [configuring, setConfiguring] = useState(false);
  const [analytics, setAnalytics] = useState(false);
  const [marketing, setMarketing] = useState(false);
  const [external, setExternal] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    const activate = (consent: CookieConsentValue) => {
      setAnalytics(consent.analytics);
      setMarketing(consent.marketing);
      setExternal(consent.external);
      setCookieConsent(consent);
    };
    const syncSavedChoice = (consent: CookieConsentValue) => {
      void ensureCsrf()
        .then(() => request<ConsentResponse>("/api/privacy/cookie-consent/", {
          method: "POST",
          body: JSON.stringify({ analytics: consent.analytics, marketing: consent.marketing, external: consent.external }),
        }))
        .catch(() => {});
    };
    void request<ConsentResponse>("/api/privacy/cookie-consent/")
      .then(({ consent }) => {
        if (!active) return;
        if (consent?.version === 3) {
          activate(consent);
        } else {
          const saved = storedCookieConsent();
          if (saved) {
            activate(saved);
            syncSavedChoice(saved);
          } else {
            clearCookieConsent();
            setOpen(true);
          }
        }
      })
      .catch(() => {
        if (!active) return;
        const saved = storedCookieConsent();
        if (saved) activate(saved);
        else { clearCookieConsent(); setOpen(true); }
      })
      .finally(() => { if (active) setReady(true); });
    const manage = () => { setError(""); setConfiguring(true); setOpen(true); };
    window.addEventListener("gca:manage-cookies", manage);
    return () => { active = false; window.removeEventListener("gca:manage-cookies", manage); };
  }, []);

  const save = async (nextAnalytics: boolean, nextMarketing: boolean, nextExternal: boolean) => {
    setSaving(true);
    setError("");
    try {
      await ensureCsrf();
      const { consent } = await request<ConsentResponse>("/api/privacy/cookie-consent/", {
        method: "POST",
        body: JSON.stringify({ analytics: nextAnalytics, marketing: nextMarketing, external: nextExternal }),
      });
      if (!consent) throw new Error("Não foi possível salvar sua preferência.");
      setAnalytics(consent.analytics);
      setMarketing(consent.marketing);
      setExternal(consent.external);
      setCookieConsent(consent);
      setOpen(false);
    } catch {
      setError("Não foi possível salvar agora. Tente novamente.");
    } finally {
      setSaving(false);
    }
  };

  if (!ready || !open) return null;
  return (
    <div className="fixed inset-x-0 bottom-0 z-[100] p-3 sm:p-5" role="dialog" aria-modal="true" aria-labelledby="cookie-title">
      <div className="mx-auto max-w-3xl rounded-2xl border border-stone-200 bg-white p-5 shadow-2xl sm:p-6">
        <h2 id="cookie-title" className="text-lg font-bold text-stone-900">Privacidade e cookies</h2>
        <p className="mt-2 text-sm leading-relaxed text-stone-600">Guardamos estas preferências neste navegador para manter sua escolha. Analytics é opcional e mede visitas e visitantes únicos estimados do site, visualizações e cliques em anúncios, dispositivo, origem e tempo aproximado para relatórios agregados. Usamos identificadores pseudonimizados, sem registrar IP para deduplicação, e os registros são removidos em até 35 dias. Não solicitamos idade, gênero ou perfil do visitante. Marketing é opcional e habilita tags do Google ou da Meta configuradas pelo anunciante. A opção Mapas e previsão permite carregar Google Maps e wttr.in automaticamente; esses provedores podem receber seu IP e dados técnicos básicos. Se desativada, cada serviço ainda pode ser carregado por toque.</p>
        <button type="button" className="mt-2 text-sm font-semibold text-amber-800 underline" onClick={() => setConfiguring(value => !value)}>
          Configurar preferências
        </button>
        <div className="mt-4 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <button type="button" disabled={saving} onClick={() => void save(false, false, false)} className="min-h-11 rounded-lg border border-stone-300 px-4 text-sm font-semibold text-stone-700 disabled:opacity-60">
            Rejeitar opcionais
          </button>
          <button type="button" disabled={saving} onClick={() => void save(true, true, true)} className="min-h-11 rounded-lg bg-amber-500 px-4 text-sm font-bold text-stone-950 disabled:opacity-60">
            Aceitar todos
          </button>
        </div>
        {error && <p className="mt-3 text-sm text-red-700" role="alert">{error}</p>}

        {configuring && <div className="mt-4 border-t border-stone-200 pt-4">
          <h3 className="font-semibold text-stone-900">Escolha por categoria</h3>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-lg bg-stone-50 p-3 text-sm"><strong>Necessários</strong><p className="mt-1 text-stone-600">Guardam suas preferências neste navegador para manter suas escolhas. Sempre ativos.</p></div>
            <label className="flex items-start gap-3 rounded-lg bg-stone-50 p-3 text-sm"><input type="checkbox" checked={analytics} onChange={e => setAnalytics(e.target.checked)} className="mt-1 accent-amber-600" /><span><strong>Analytics</strong><span className="mt-1 block text-stone-600">Mede visitas e visitantes únicos estimados do site, visualizações e cliques em anúncios, dispositivo, origem e tempo aproximado. Usa identificadores pseudonimizados, sem IP para deduplicação, removidos em até 35 dias.</span></span></label>
            <label className="flex items-start gap-3 rounded-lg bg-stone-50 p-3 text-sm"><input type="checkbox" checked={marketing} onChange={e => setMarketing(e.target.checked)} className="mt-1 accent-amber-600" /><span><strong>Marketing</strong><span className="mt-1 block text-stone-600">Ativa tags do Google e da Meta configuradas pelo anunciante na página dele.</span></span></label>
            <label className="flex items-start gap-3 rounded-lg bg-stone-50 p-3 text-sm"><input type="checkbox" checked={external} onChange={e => setExternal(e.target.checked)} className="mt-1 accent-amber-600" /><span><strong>Mapas e previsão</strong><span className="mt-1 block text-stone-600">Permite carregar Google Maps e wttr.in automaticamente. Esses provedores podem receber seu IP e dados básicos do navegador. Se desativar, ainda pode abrir cada serviço com um toque.</span></span></label>
          </div>
          <div className="mt-4 flex justify-end">
            <button type="button" disabled={saving} onClick={() => void save(analytics, marketing, external)} className="min-h-11 rounded-lg bg-stone-900 px-4 text-sm font-bold text-white disabled:opacity-60">Salvar preferências</button>
          </div>
        </div>}
      </div>
    </div>
  );
}
