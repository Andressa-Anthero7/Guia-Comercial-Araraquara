export interface CookieConsentValue {
  version: number;
  analytics: boolean;
  marketing: boolean;
  external: boolean;
}

export const COOKIE_CONSENT_EVENT = "gca:cookie-consent-change";
const CONSENT_STORAGE_KEY = "gca-cookie-consent-v3";
let memoryValue: CookieConsentValue | null = null;

export function storedCookieConsent(): CookieConsentValue | null {
  try {
    if (typeof window === "undefined") return null;
    const raw = window.localStorage.getItem(CONSENT_STORAGE_KEY);
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<CookieConsentValue>;
    if (value.version !== 3 || typeof value.analytics !== "boolean" || typeof value.marketing !== "boolean" || typeof value.external !== "boolean") return null;
    return value as CookieConsentValue;
  } catch {
    return null;
  }
}

export function currentCookieConsent(): CookieConsentValue | null {
  return memoryValue ?? storedCookieConsent();
}

export function setCookieConsent(value: CookieConsentValue) {
  memoryValue = value;
  try { window.localStorage.setItem(CONSENT_STORAGE_KEY, JSON.stringify(value)); }
  catch { /* Keep the in-memory choice if persistent browser storage is unavailable. */ }
  window.dispatchEvent(new CustomEvent(COOKIE_CONSENT_EVENT, { detail: value }));
}

export function clearCookieConsent() {
  memoryValue = null;
  try { window.localStorage.removeItem(CONSENT_STORAGE_KEY); }
  catch { /* Ignore unavailable browser storage. */ }
  window.dispatchEvent(new CustomEvent(COOKIE_CONSENT_EVENT, { detail: null }));
}
