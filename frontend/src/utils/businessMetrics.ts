import { request } from "../api";
import { COOKIE_CONSENT_EVENT, currentCookieConsent } from "./cookieConsent";

const queued = new Set<string>();
const recordedThisPage = new Set<string>();
let flushTimer: number | undefined;

export type BusinessMetricEvent = "view" | "whatsapp" | "phone" | "email" | "website" | "instagram" | "map" | "about" | "reviews";

export function trackBusinessEvent(slug: string, event: BusinessMetricEvent) {
  if (!slug || !currentCookieConsent()?.analytics) return;
  void request(`/api/businesses/${encodeURIComponent(slug)}/events/`, {
    method: "POST",
    body: JSON.stringify({ event }),
    keepalive: true,
  }).catch(() => {
    // Metrics must never interrupt browsing.
  });
}

async function flushImpressions() {
  flushTimer = undefined;
  if (!currentCookieConsent()?.analytics) return;
  const slugs = [...queued].slice(0, 30);
  slugs.forEach((slug) => queued.delete(slug));
  if (!slugs.length) return;
  try {
    await request<void>("/api/businesses/impressions/", {
      method: "POST",
      body: JSON.stringify({ slugs }),
      keepalive: true,
    });
  } catch {
    // Metrics must never interrupt browsing.
  }
  if (queued.size) flushTimer = window.setTimeout(() => void flushImpressions(), 350);
}

if (typeof window !== "undefined") window.addEventListener(COOKIE_CONSENT_EVENT, () => {
  if (currentCookieConsent()?.analytics && queued.size && !flushTimer) flushTimer = window.setTimeout(() => void flushImpressions(), 0);
});

export function trackBusinessImpression(slug: string) {
  if (!slug || recordedThisPage.has(slug)) return;
  recordedThisPage.add(slug);
  queued.add(slug);
  if (queued.size >= 20) {
    if (flushTimer) window.clearTimeout(flushTimer);
    void flushImpressions();
    return;
  }
  if (!flushTimer) flushTimer = window.setTimeout(() => void flushImpressions(), 350);
}
