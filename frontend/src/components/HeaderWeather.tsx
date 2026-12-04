import { useCallback, useEffect, useRef, useState } from "react";
import { CloudSun } from "lucide-react";
import { COOKIE_CONSENT_EVENT, currentCookieConsent } from "../utils/cookieConsent";

const WEATHER_URL = "https://wttr.in/Araraquara?format=j1&lang=pt";
const REFRESH_MS = 15 * 60 * 1000;

type Weather = { temperature: number; low: number; high: number; description: string; checked: string };

export function HeaderWeather() {
  const [weather, setWeather] = useState<Weather | null>(null);
  const [loading, setLoading] = useState(false);
  const [attempted, setAttempted] = useState(false);
  const [externalAllowed, setExternalAllowed] = useState(() => currentCookieConsent()?.external ?? false);
  const activeController = useRef<AbortController | null>(null);
  const lastAttemptAt = useRef(0);

  const loadWeather = useCallback(async (force = false) => {
    if (activeController.current || (!force && Date.now() - lastAttemptAt.current < REFRESH_MS)) return;
    const controller = new AbortController();
    activeController.current = controller;
    lastAttemptAt.current = Date.now();
    setLoading(true);
    setAttempted(true);
    const timeout = window.setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(WEATHER_URL, { signal: controller.signal, credentials: "omit" });
      if (!response.ok) throw new Error("Weather unavailable");
      const data = await response.json();
      const current = data.current_condition?.[0];
      const today = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit" }).format(new Date());
      const day = data.weather?.find((item: { date: string }) => item.date === today);
      if (!current || !day) throw new Error("Weather out of date");
      const values = [current.temp_C, day.mintempC, day.maxtempC];
      if (values.some(value => value == null || value === "" || !Number.isFinite(Number(value)))) throw new Error("Invalid weather");
      setWeather({
        temperature: Math.round(Number(current.temp_C)), low: Math.round(Number(day.mintempC)), high: Math.round(Number(day.maxtempC)),
        description: current.lang_pt?.[0]?.value || "Condições atuais",
        checked: new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit" }).format(new Date()),
      });
    } catch {
      setWeather(null);
    } finally {
      window.clearTimeout(timeout);
      if (activeController.current === controller) {
        activeController.current = null;
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const syncConsent = () => {
      const allowed = currentCookieConsent()?.external ?? false;
      setExternalAllowed(allowed);
      if (!allowed) {
        activeController.current?.abort();
        activeController.current = null;
        lastAttemptAt.current = 0;
        setWeather(null);
        setAttempted(false);
        setLoading(false);
      }
    };
    syncConsent();
    window.addEventListener(COOKIE_CONSENT_EVENT, syncConsent);
    return () => {
      window.removeEventListener(COOKIE_CONSENT_EVENT, syncConsent);
      activeController.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!externalAllowed) return;
    void loadWeather();
    const timer = window.setInterval(() => void loadWeather(), REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [externalAllowed, loadWeather]);

  const requestManually = () => { void loadWeather(true); };

  return <div className="border-t border-stone-100 bg-stone-50/80" aria-label="Tempo em Araraquara">
    <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 text-[11px] text-stone-600 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="inline-flex items-center gap-1.5 font-semibold text-stone-800"><CloudSun aria-hidden="true" className="h-4 w-4 text-amber-600" />Araraquara</span>
        {weather ? <>
          <span className="font-bold text-stone-900">{weather.temperature}°C <span className="font-normal text-stone-500">agora</span></span>
          <span>{weather.description}</span>
          <span>Hoje: {weather.low}° / {weather.high}°</span>
          <span className="text-[10px] text-stone-500">Consultado às {weather.checked} · wttr.in</span>
        </> : externalAllowed ? <>
          {loading ? <span>Carregando previsão…</span> : attempted ? <button type="button" onClick={requestManually} className="font-semibold text-stone-600 underline">Tentar previsão novamente</button> : <span>Carregando previsão automaticamente…</span>}
        </> : <>
          <button type="button" onClick={requestManually} disabled={loading} className="font-semibold text-stone-600 underline decoration-stone-300 underline-offset-2 hover:text-stone-800 disabled:opacity-60">
            {loading ? "Consultando…" : attempted ? "Tentar previsão novamente" : "Ver previsão do tempo"}
          </button>
          {!attempted && <span className="text-[10px] text-stone-500">Autorize nas preferências para carregar automaticamente</span>}
        </>}
      </div>
      {weather && <a href="https://wttr.in/Araraquara?lang=pt" target="_blank" rel="noopener noreferrer" className="text-[10px] text-stone-500 underline decoration-stone-300 underline-offset-2 hover:text-stone-800">wttr.in</a>}
    </div>
  </div>;
}
