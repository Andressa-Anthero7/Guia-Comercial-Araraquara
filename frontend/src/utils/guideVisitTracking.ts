import { request } from "../api";
import { COOKIE_CONSENT_EVENT, currentCookieConsent } from "./cookieConsent";

const STORAGE_KEY = "gca-guide-visit-v1";
const SESSION_TIMEOUT_MS = 30 * 60 * 1000;
const DAY_MS = 24 * 60 * 60 * 1000;
let memoryVisit: VisitContext | null = null;

interface VisitContext {
  id: string;
  startedAt: number;
  lastActivity: number;
  seconds: number;
  acted: boolean;
  device: "mobile" | "tablet" | "desktop";
  source: "direct" | "search" | "social" | "internal" | "other";
}

function uuid() {
  if (typeof crypto !== "undefined" && crypto.randomUUID) return crypto.randomUUID();
  if (typeof crypto === "undefined" || !crypto.getRandomValues) return `${Date.now()}-${Math.random().toString(36).slice(2)}`;
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);
  return [...bytes].map(value => value.toString(16).padStart(2, "0")).join("");
}

function deviceType(): VisitContext["device"] {
  const agent = navigator.userAgent.toLowerCase();
  if (/ipad|tablet|playbook|silk/.test(agent) || (/android/.test(agent) && !/mobile/.test(agent))) return "tablet";
  if (/mobile|iphone|ipod|android/.test(agent) || window.matchMedia("(max-width: 767px)").matches) return "mobile";
  return "desktop";
}

function sourceType(): VisitContext["source"] {
  const params = new URLSearchParams(location.search);
  const campaignSource = (params.get("utm_source") ?? "").toLowerCase();
  const campaignMedium = (params.get("utm_medium") ?? "").toLowerCase();
  if (/(google|bing|yahoo|duckduckgo|search)/.test(campaignSource) || campaignMedium === "organic") return "search";
  if (/(facebook|instagram|tiktok|youtube|linkedin|twitter|x\.com)/.test(campaignSource) || /social/.test(campaignMedium)) return "social";

  if (!document.referrer) return "direct";
  try {
    const host = new URL(document.referrer).hostname.toLowerCase();
    if (host === location.hostname.toLowerCase()) return "internal";
    if (/(^|\.)(google\.|bing\.|yahoo\.|duckduckgo\.)/.test(host)) return "search";
    if (/(^|\.)(facebook\.com|instagram\.com|tiktok\.com|youtube\.com|youtu\.be|linkedin\.com|twitter\.com|x\.com)$/.test(host)) return "social";
    return "other";
  } catch {
    return "other";
  }
}

function readStored(): VisitContext | null {
  try {
    const value = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "null") as VisitContext | null;
    if (!value || typeof value.id !== "string" || !Number.isFinite(value.startedAt) || !Number.isFinite(value.lastActivity)) return null;
    value.seconds = Number.isFinite(value.seconds) ? value.seconds : 0;
    return value;
  } catch {
    return memoryVisit;
  }
}

function persist(value: VisitContext) {
  memoryVisit = value;
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(value)); }
  catch { /* Keep the visit in memory if browser storage is unavailable. */ }
}

function clearStoredVisit() {
  memoryVisit = null;
  try { sessionStorage.removeItem(STORAGE_KEY); }
  catch { /* Ignore unavailable browser storage. */ }
}

function startVisit(): VisitContext {
  const now = Date.now();
  const value: VisitContext = {
    id: uuid(), startedAt: now, lastActivity: now, seconds: 0, acted: false,
    device: deviceType(), source: sourceType(),
  };
  persist(value);
  return value;
}

function currentVisit(): VisitContext {
  const now = Date.now();
  const value = readStored();
  const crossedDay = value && new Date(value.startedAt).toDateString() !== new Date(now).toDateString();
  if (!value || crossedDay || now - value.lastActivity >= SESSION_TIMEOUT_MS || now - value.startedAt >= DAY_MS) return startVisit();
  return value;
}

function sendVisit(value: VisitContext, seconds: number) {
  if (!currentCookieConsent()?.analytics) return;
  void request<void>("/api/guide/visit/", {
    method: "POST",
    body: JSON.stringify({ visit: value.id, seconds, acted: value.acted, device: value.device, source: value.source }),
    keepalive: true,
  }).catch(() => {
    // Analytics must never interrupt the visitor's browsing.
  });
}

export function startGuideVisitTracking() {
  let visit: VisitContext | null = currentCookieConsent()?.analytics ? currentVisit() : null;
  let active = true;
  let visibleSeconds = visit?.seconds ?? 0;
  let visibleSince = visit && !document.hidden ? Date.now() : null;
  const syncVisit = () => {
    const next = currentVisit();
    if (next.id !== visit?.id) {
      visit = next;
      visibleSeconds = next.seconds ?? 0;
      visibleSince = document.hidden ? null : Date.now();
    }
    return visit;
  };
  const send = () => {
    if (!active || !visit) return;
    const now = Date.now();
    if (visibleSince !== null) {
      visibleSeconds += Math.max(0, now - visibleSince) / 1000;
      visibleSince = now;
    }
    visit.seconds = Math.min(86400, Math.floor(visibleSeconds));
    persist(visit);
    sendVisit(visit, visit.seconds);
  };
  const markAction = () => {
    if (!active || !currentCookieConsent()?.analytics) return;
    visit = syncVisit();
    if (!visit) return;
    visit.acted = true;
    const now = Date.now();
    if (now - visit.lastActivity > 10_000) visit.lastActivity = now;
    persist(visit);
  };
  const consentChanged = () => {
    if (currentCookieConsent()?.analytics) {
      visit = syncVisit();
      send();
    } else {
      visit = null;
      clearStoredVisit();
    }
  };
  const visibilityChanged = () => {
    if (document.hidden) { send(); visibleSince = null; }
    else if (currentCookieConsent()?.analytics) { visit = syncVisit(); if (visibleSince === null) visibleSince = Date.now(); send(); }
  };
  const interval = window.setInterval(() => { if (!document.hidden) send(); }, 30_000);

  if (currentCookieConsent()?.analytics) send();
  document.addEventListener("pointerdown", markAction, { passive: true });
  document.addEventListener("keydown", markAction);
  document.addEventListener("visibilitychange", visibilityChanged);
  window.addEventListener("focus", visibilityChanged);
  window.addEventListener("pagehide", send);
  window.addEventListener(COOKIE_CONSENT_EVENT, consentChanged);

  return () => {
    send();
    active = false;
    window.clearInterval(interval);
    document.removeEventListener("pointerdown", markAction);
    document.removeEventListener("keydown", markAction);
    document.removeEventListener("visibilitychange", visibilityChanged);
    window.removeEventListener("focus", visibilityChanged);
    window.removeEventListener("pagehide", send);
    window.removeEventListener(COOKIE_CONSENT_EVENT, consentChanged);
  };
}
