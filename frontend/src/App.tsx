import { advertiserAuthTarget, advertiserRouteEvent } from "./advertiserRoutes";
import { lazy, Suspense, useState, useEffect, useLayoutEffect, useMemo, useCallback } from "react";
import { Capacitor } from "@capacitor/core";
import { Header } from "./components/Header";
import { FeaturedCarousel } from "./components/FeaturedCarousel";
import { FeaturedAdvertiserCTA } from "./components/FeaturedAdvertiserCTA";
import { AdvertiserPagination } from "./components/AdvertiserPagination";
import { CategoryList } from "./components/CategoryList";
import { BusinessCard } from "./components/BusinessCard";
import { AdvertiserInvitations } from "./components/AdvertiserInvitations";
import { BusinessModal } from "./components/BusinessModal";
import { CouponSection } from "./components/CouponSection";
import { EventSection } from "./components/EventSection";
import { UsefulNumbersSection } from "./components/UsefulNumbersSection";
import { StickySearchBar } from "./components/StickySearchBar";
import { BusinessLandingPage } from "./components/BusinessLandingPage";
import { Footer } from "./components/Footer";
import { Faq } from "./components/Faq";
import { PortalStatus } from "./components/PortalStatus";
import { refreshCategories, useCategories } from "./categories";
import { normalizeSearch } from "./utils/search";
import { businessViewUrl, hasBusinessPage, GUIDE_ORIGIN, GUIDE_TITLE, GUIDE_DESCRIPTION, setSearchMetadata, setBusinessMetadata } from "./utils/organicSearch";
import { startGuideVisitTracking } from "./utils/guideVisitTracking";
const Backoffice = lazy(() => import("./management/Management").then(module => ({ default: module.Backoffice })));
const BackofficeLogin = lazy(() => import("./components/BackofficeLogin").then(module => ({ default: module.BackofficeLogin })));
const localAdvertiser = import.meta.env.DEV || import.meta.env.MODE === "test";
const AdvertiserLogin = lazy(() => localAdvertiser
  ? import("./components/AdvertiserLogin").then(module => ({ default: module.AdvertiserLogin }))
  : Promise.resolve({ default: () => null }));
const AdvertiserPortal = lazy(() => localAdvertiser
  ? import("./components/AdvertiserPortal").then(module => ({ default: module.AdvertiserPortal }))
  : Promise.resolve({ default: () => null }));
const AdvertiserMap = lazy(() => import.meta.env.DEV
  ? import("./components/AdvertiserMap").then(module => ({ default: module.AdvertiserMap }))
  : Promise.resolve({ default: () => null }));
const BusinessFormModal = lazy(() => import("./components/BusinessFormModal").then(module => ({ default: module.BusinessFormModal })));

import { Business, Review, Coupon, Event, UsefulNumber } from "./types";
import {
  authenticationRedirectUrl,
  createPublicBusiness,
  createReview,
  deleteBackofficeBusiness,
  getSession,
  loadCachedPortalBusinesses,
  loadCachedPublicDirectory,
  loadPublicBusiness,
  loadPublicDirectory,
  loadFeaturedRotation,
  loadPortalData,
  loadPublicReviews,
  loginBackoffice,
  loginAdvertiser,
  logoutBackoffice,
  saveBackofficeBusiness,
  changeBackofficeBusinessStatus,
  BackofficeSession,
  PortalSection,
  PublicDirectoryPage
} from "./api";
import { SlidersHorizontal, Sparkles, Building2, Store, List, MapPin, Calendar, ArrowRight } from "lucide-react";

const GUIDE_DOMAIN = "guiacomararaquara.com.br";
const mapFeatureEnabled = import.meta.env.DEV;
const viewLoading = <div role="status" className="flex min-h-screen items-center justify-center text-stone-600">Carregando...</div>;

function tenantSubdomain(hostname: string) {
  const normalizedHost = hostname.toLowerCase().replace(/\.$/, "");
  if (normalizedHost.endsWith(".localhost")) {
    return normalizedHost.slice(0, -".localhost".length);
  }
  const suffix = `.${GUIDE_DOMAIN}`;
  if (!normalizedHost.endsWith(suffix)) return "";
  const subdomain = normalizedHost.slice(0, -suffix.length);
  return subdomain && !["www", "api", "admin", "backoffice", "mail"].includes(subdomain)
    ? subdomain
    : "";
}

export default function App() {
  const isNativeApp = Capacitor.isNativePlatform();
  // The query parameter is a shareable fallback while a customer's custom domain is pending.
  const subdomainPreview = new URLSearchParams(window.location.search).get("subdomain")?.toLowerCase() ?? "";
  const currentTenantSubdomain = tenantSubdomain(window.location.hostname) || subdomainPreview;
  const [currentPath, setCurrentPath] = useState(() => window.location.pathname);
  const searchCategories = useCategories();
  const isAdvertiserArea = localAdvertiser && /^\/(anunciante|area-do-anunciante)(?:\/|$)/.test(currentPath);
  const isBackofficeArea = /^\/backoffice(?:\/|$)/.test(currentPath);
  const businessSlug = /^\/empresa\/([-a-zA-Z0-9_]+)\/?$/.exec(currentPath)?.[1] ?? "";
  const categorySlug = /^\/categoria\/([-a-zA-Z0-9_]+)\/?$/.exec(currentPath)?.[1] ?? "";
  const isEventsPage = /^\/eventos\/?$/.test(currentPath);
  const isMapPage = mapFeatureEnabled && /^\/mapa(?:\/perto-de-mim)?\/?$/.test(currentPath);
  const isNearbyMapPage = mapFeatureEnabled && /^\/mapa\/perto-de-mim\/?$/.test(currentPath);
  const isKnownPage = currentPath === "/" || currentPath === "/index.html" || isEventsPage || isMapPage || Boolean(businessSlug) || Boolean(categorySlug) || isAdvertiserArea || isBackofficeArea;
  const sessionArea = isAdvertiserArea ? "advertiser" : isBackofficeArea ? "backoffice" : "";
  const authenticationUrl = authenticationRedirectUrl(currentPath);
  const [advertiserLoginNotice, setAdvertiserLoginNotice] = useState("");
  const [isBackofficeAuthenticated, setIsBackofficeAuthenticated] = useState(false);
  const [isSessionChecked, setIsSessionChecked] = useState(false);
  const [backofficeSession, setBackofficeSession] = useState<BackofficeSession>({
    is_authenticated: false, is_backoffice: false, username: "", name: "", email: ""
  });

  const [cachedPortalBusinesses] = useState(loadCachedPortalBusinesses);
  const [businesses, setBusinesses] = useState<Business[]>(cachedPortalBusinesses ?? []);
  const [mapBusinesses, setMapBusinesses] = useState<Business[]>([]);
  const [directoryView, setDirectoryView] = useState<'list' | 'map'>(() => mapFeatureEnabled && (isMapPage || ['#mapa', '#mapa#user'].includes(window.location.hash)) ? 'map' : 'list');
  const isMapDirectoryView = mapFeatureEnabled && directoryView === 'map';
  const isPublicDirectoryPage = isKnownPage && !sessionArea && !currentTenantSubdomain && !businessSlug && !isEventsPage && !isMapDirectoryView;
  const [directoryResponse, setDirectoryResponse] = useState<{ key: string; filterKey: string; data: PublicDirectoryPage } | null>(null);
  const [directoryFailureKey, setDirectoryFailureKey] = useState("");
  const [nearbyRequested, setNearbyRequested] = useState(() => mapFeatureEnabled && (isNearbyMapPage || window.location.hash === '#mapa#user'));
  const [reviews, setReviews] = useState<Review[]>([]);
  const [coupons, setCoupons] = useState<Coupon[]>([]);
  const [events, setEvents] = useState<Event[]>([]);
  const [usefulNumbers, setUsefulNumbers] = useState<UsefulNumber[]>([]);
  const [isPortalLoaded, setIsPortalLoaded] = useState(cachedPortalBusinesses !== null);
  const [portalUnavailable, setPortalUnavailable] = useState<PortalSection[]>([]);
  const [portalAttempt, setPortalAttempt] = useState(0);
  const retryPortal = () => setPortalAttempt((attempt) => attempt + 1);
  const updateDirectoryUrl = (path: '/' | '/mapa/' | '/mapa/perto-de-mim/') => {
    const url = new URL(window.location.href);
    if (url.pathname === path && !url.hash) return;
    url.pathname = path;
    url.hash = '';
    window.history.pushState(null, '', url);
    setCurrentPath(path);
  };
  const chooseDirectoryView = (view: 'list' | 'map') => {
    if (view === 'map' && !import.meta.env.DEV) return;
    setDirectoryView(view);
    setNearbyRequested(false);
    if (view === 'map' && import.meta.env.DEV) updateDirectoryUrl('/mapa/');
    else updateDirectoryUrl('/');
  };
  const publicBusiness = businesses.find(business => business.slug === businessSlug && (business.status ?? "active") === "active");
  const portalLoadPath = isEventsPage ? "/eventos/" : import.meta.env.DEV && isMapDirectoryView ? "/mapa/" : businessSlug ? `/empresa/${businessSlug}/` : isKnownPage && !sessionArea ? "/" : currentPath;
  const trackPublicVisit = isKnownPage && !isAdvertiserArea && !isBackofficeArea;

  useEffect(() => {
    if (!trackPublicVisit) return;
    return startGuideVisitTracking();
  }, [currentPath, trackPublicVisit]);

  useEffect(() => {
    if (sessionArea) { setSearchMetadata(isAdvertiserArea ? "Área do Anunciante" : "Backoffice", "Área de acesso do Guia Comercial Araraquara.", undefined, true); return; }
    if (businessSlug) {
      if (publicBusiness) setBusinessMetadata(publicBusiness);
      else if (isPortalLoaded && !portalUnavailable.includes("businesses")) setSearchMetadata("Empresa não encontrada | Guia Comercial Araraquara", "Empresa não encontrada no guia.", undefined, true);
      return;
    }
    if (isMapPage) {
      const title = isNearbyMapPage ? "Perto de mim | Mapa de anunciantes de Araraquara" : "Mapa de anunciantes | Guia Comercial Araraquara";
      const description = isNearbyMapPage ? "Encontre anunciantes próximos à sua localização em Araraquara." : "Explore no mapa os comércios e serviços de Araraquara.";
      setSearchMetadata(title, description, GUIDE_ORIGIN + (isNearbyMapPage ? "/mapa/perto-de-mim/" : "/mapa/"));
      return;
    }
    if (categorySlug) {
      const category = searchCategories.find((item) => item.slug === categorySlug);
      const label = category?.name || categorySlug.replace(/-/g, " ");
      if (!isPortalLoaded || portalUnavailable.includes("businesses")) return;
      const hasPublishedBusiness = businesses.some(business =>
        business.category === categorySlug && (business.status ?? "active") === "active"
      );
      setSearchMetadata(`${label} em Araraquara | Guia Comercial Araraquara`, `Encontre empresas de ${label.toLowerCase()} em Araraquara. Consulte contatos, endereços e serviços locais.`, GUIDE_ORIGIN + `/categoria/${categorySlug}/`, !hasPublishedBusiness);
      return;
    }
    if (!isKnownPage) { setSearchMetadata("Página não encontrada | Guia Comercial Araraquara", "Página não encontrada.", undefined, true); return; }
    if (currentTenantSubdomain) return;
    if (isEventsPage) { setSearchMetadata("Eventos em Araraquara | Guia Comercial Araraquara", "Confira eventos, feiras, shows e a programação cultural de Araraquara.", GUIDE_ORIGIN + "/eventos/"); return; }
    setSearchMetadata(GUIDE_TITLE, GUIDE_DESCRIPTION, GUIDE_ORIGIN + "/");
  }, [sessionArea, isAdvertiserArea, businessSlug, categorySlug, businesses, publicBusiness, searchCategories, isPortalLoaded, portalUnavailable, isKnownPage, currentTenantSubdomain, isEventsPage, isMapPage, isNearbyMapPage]);

  useLayoutEffect(() => {
    if (!isEventsPage) return;
    // Loading inserts the cards above the FAQ; keep browser scroll anchoring
    // and restored scroll positions from moving the initial view down the page.
    window.scrollTo({ top: 0, left: 0, behavior: "instant" });
    if (!isPortalLoaded) return;
    const root = document.getElementById("root");
    const focusDisplay = () => {
      if (root?.inert) return;
      document.getElementById("events-title")?.focus({ preventScroll: true });
      window.scrollTo({ top: 0, left: 0, behavior: "instant" });
      observer.disconnect();
    };
    // The loading overlay keeps the application inert until images are ready.
    const observer = new MutationObserver(focusDisplay);
    if (root) observer.observe(root, { attributes: true, attributeFilter: ["inert"] });
    focusDisplay();
    return () => observer.disconnect();
  }, [isEventsPage, isPortalLoaded]);

  // --- Filtering & UI States ---
  const [selectedCategory, setSelectedCategory] = useState<string | null>(categorySlug || null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedNeighborhood, setSelectedNeighborhood] = useState("");
  const isStickySearchVisible = !isEventsPage;
  const [activeSection, setActiveSection] = useState("comercios");

  // --- Modal States ---
  const [selectedBusinessForModal, setSelectedBusinessForModal] = useState<Business | null>(null);
  const [isRegisterModalOpen, setIsRegisterModalOpen] = useState(false);

  useEffect(() => {
    const redirectLegacyEvents = () => {
      if ((window.location.pathname === "/" || window.location.pathname === "/index.html") && window.location.hash === "#eventos") {
        window.location.replace("/eventos/");
      }
    };
    redirectLegacyEvents();
    window.addEventListener("hashchange", redirectLegacyEvents);
    return () => window.removeEventListener("hashchange", redirectLegacyEvents);
  }, []);

  useEffect(() => {
    const syncDirectoryFromUrl = () => {
      if (!import.meta.env.DEV) return;
      const hash = window.location.hash;
      const path = window.location.pathname;
      const isMap = mapFeatureEnabled && (/^\/mapa(?:\/perto-de-mim)?\/?$/.test(path) || hash === '#mapa' || hash === '#mapa#user');
      setCurrentPath(path);
      setDirectoryView(isMap ? 'map' : 'list');
      setNearbyRequested(/^\/mapa\/perto-de-mim\/?$/.test(path) || hash === '#mapa#user');
    };
    window.addEventListener('hashchange', syncDirectoryFromUrl);
    window.addEventListener('popstate', syncDirectoryFromUrl);
    return () => {
      window.removeEventListener('hashchange', syncDirectoryFromUrl);
      window.removeEventListener('popstate', syncDirectoryFromUrl);
    };
  }, []);

  useEffect(() => {
    const handleRouteChange = () => setCurrentPath(window.location.pathname);
    window.addEventListener("popstate", handleRouteChange);
    window.addEventListener(advertiserRouteEvent, handleRouteChange);
    return () => { window.removeEventListener("popstate", handleRouteChange); window.removeEventListener(advertiserRouteEvent, handleRouteChange); };
  }, []);

  useEffect(() => {
    setSelectedCategory(categorySlug || null);
  }, [categorySlug]);

  useEffect(() => {
    window.dispatchEvent(new CustomEvent("gca:route-change"));
  }, [currentPath]);

  useEffect(() => {
    if (authenticationUrl) {
      window.location.replace(authenticationUrl);
      return;
    }
    if (!sessionArea) return;
    let active = true;
    setIsSessionChecked(false);
    getSession()
      .then((session) => {
        if (!active) return;
        setBackofficeSession(session);
        setIsBackofficeAuthenticated(session.is_backoffice === true);
      })
      .catch(() => { if (active) setIsBackofficeAuthenticated(false); })
      .finally(() => { if (active) setIsSessionChecked(true); });
    return () => { active = false; };
  }, [sessionArea, authenticationUrl]);

  useEffect(() => {
    if (authenticationUrl || !isAdvertiserArea || !isSessionChecked) return;
    const target = advertiserAuthTarget(Boolean(backofficeSession.is_advertiser), currentPath, window.location.search, window.location.hash);
    if (window.location.pathname + window.location.search + window.location.hash === target) return;
    window.history.replaceState({ ...window.history.state }, "", target);
    setCurrentPath(window.location.pathname);
    window.dispatchEvent(new window.Event(advertiserRouteEvent));
  }, [authenticationUrl, isAdvertiserArea, isSessionChecked, backofficeSession.is_advertiser, currentPath]);

  useEffect(() => {
    if (sessionArea || !isKnownPage) return;
    let active = true;
    if (!cachedPortalBusinesses) setIsPortalLoaded(false);
    refreshCategories().then((categoriesLoaded) => {
      if (!active || categoriesLoaded) return;
      setPortalUnavailable((current) => current.includes("categories") ? current : [...current, "categories"]);
    });
    loadPortalData((loadedBusinesses, businessesUnavailable) => {
      if (!active) return;
      if (isMapDirectoryView) setMapBusinesses(loadedBusinesses);
      else {
        setBusinesses(loadedBusinesses);
        setMapBusinesses([]);
      }
      setPortalUnavailable((current) => businessesUnavailable && !cachedPortalBusinesses
        ? current.includes("businesses") ? current : [...current, "businesses"]
        : current.filter((section) => section !== "businesses"));
      setIsPortalLoaded(true);
    }, { businessSlug, eventsPage: isEventsPage, mapPage: isMapDirectoryView, skipBusinesses: isPublicDirectoryPage })
      .then((data) => {
        if (!active) return;
        setReviews(data.reviews);
        setCoupons(data.coupons);
        setEvents(data.events);
        setUsefulNumbers(data.usefulNumbers);
        setPortalUnavailable((current) => [
          ...new Set([...current.filter((section) => section === "categories" || (isPublicDirectoryPage && section === "businesses")), ...data.unavailable]),
        ]);
        setIsPortalLoaded(true);
      })
      .catch(() => {
        if (!active) return;
        if (isMapDirectoryView) setMapBusinesses([]);
        else if (!isPublicDirectoryPage) setBusinesses(cachedPortalBusinesses ?? []);
        setReviews([]);
        setCoupons([]);
        setEvents([]);
        setUsefulNumbers([]);
        setPortalUnavailable([...(cachedPortalBusinesses || isPublicDirectoryPage ? [] : ["businesses" as const]), "reviews", "coupons", "events", "usefulNumbers", "categories"]);
        setIsPortalLoaded(true);
      });
    return () => { active = false; };
  }, [portalLoadPath, sessionArea, portalAttempt, isKnownPage, isPublicDirectoryPage]);

  const openMapBusinessDetails = useCallback(async (business: Business) => {
    try {
      setSelectedBusinessForModal(await loadPublicBusiness(business.slug || business.id));
    } catch {
      setSelectedBusinessForModal(business);
    }
  }, []);

  const openCouponBusinessDetails = useCallback(async (business: Business | string) => {
    if (typeof business !== "string") {
      setSelectedBusinessForModal(business);
      return;
    }
    try {
      setSelectedBusinessForModal(await loadPublicBusiness(business));
    } catch {
      // Keep the coupon usable even if the business details endpoint is temporarily unavailable.
    }
  }, []);

  useEffect(() => {
    const selected = selectedBusinessForModal;
    if (!selected) return;
    let active = true;
    setReviews([]);
    setPortalUnavailable((current) => current.filter((section) => section !== "reviews"));
    loadPublicReviews(selected.slug)
      .then((loaded) => { if (active) setReviews(loaded); })
      .catch(() => { if (active) setPortalUnavailable((current) => current.includes("reviews") ? current : [...current, "reviews"]); });
    return () => { active = false; };
  }, [selectedBusinessForModal]);

  useEffect(() => {
    if (!currentTenantSubdomain || !isPortalLoaded) return;
    const tenantBusiness = businesses.find(
      (business) => business.publicSubdomain === currentTenantSubdomain && hasBusinessPage(business) && (business.status ?? "active") === "active"
    );
    if (!tenantBusiness?.slug) return;
    let active = true;
    setReviews([]);
    setPortalUnavailable((current) => current.filter((section) => section !== "reviews"));
    loadPublicReviews(tenantBusiness.slug)
      .then((loaded) => { if (active) setReviews(loaded); })
      .catch(() => { if (active) setPortalUnavailable((current) => current.includes("reviews") ? current : [...current, "reviews"]); });
    return () => { active = false; };
  }, [currentTenantSubdomain, isPortalLoaded, businesses]);

  useEffect(() => {
    if (currentPath !== "/" && currentPath !== "/index.html") return;
    const params = new URLSearchParams(window.location.search);
    const businessReference = params.get("visualizar") || params.get("empresa");
    if (!businessReference) return;
    let active = true;
    loadPublicBusiness(businessReference).then((business) => {
      if (!active || (business.status ?? "active") !== "active") return;
      if (hasBusinessPage(business)) window.location.replace(businessViewUrl(business));
      else setSelectedBusinessForModal(business);
    }).catch(() => {});
    return () => { active = false; };
  }, [currentPath]);

  const closeBusinessDetails = () => {
    setSelectedBusinessForModal(null);
    const url = new URL(window.location.href);
    if (url.searchParams.has("empresa") || url.searchParams.has("visualizar")) {
      url.searchParams.delete("empresa");
      url.searchParams.delete("visualizar");
      window.history.replaceState({}, "", `${url.pathname}${url.search}${url.hash}`);
    }
  };

  const navigateTo = (path: string) => {
    window.history.pushState({}, "", path);
    setCurrentPath(path);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  // --- Search & Filter Logic ---
  const [directorySeed] = useState(() => {
    if (typeof crypto !== "undefined" && "getRandomValues" in crypto) {
      const values = new Uint32Array(2);
      crypto.getRandomValues(values);
      return (values[0] & 0x1fffff) * 0x100000000 + values[1];
    }
    return Math.floor(Math.random() * Number.MAX_SAFE_INTEGER);
  });
  const [directoryPageSize, setDirectoryPageSize] = useState(() => window.matchMedia("(max-width: 639px)").matches ? 6 : 12);
  useEffect(() => {
    const mobile = window.matchMedia("(max-width: 639px)");
    const update = () => setDirectoryPageSize(mobile.matches ? 6 : 12);
    mobile.addEventListener("change", update);
    return () => mobile.removeEventListener("change", update);
  }, []);
  const [pagination, setPagination] = useState({ key: "", page: 1 });
  const shuffledBusinesses = useMemo(() => {
    // Seeded per visit: changing pages and opening cards keep the same order.
    const rank = (id: string) => {
      let value = directorySeed;
      for (const character of id) value = Math.imul(value ^ character.charCodeAt(0), 16777619);
      value ^= value >>> 16;
      value = Math.imul(value, 0x85ebca6b);
      value ^= value >>> 13;
      return value >>> 0;
    };
    return [...businesses].sort((a, b) => rank(a.id) - rank(b.id) || a.id.localeCompare(b.id));
  }, [businesses, directorySeed]);
  const visibleBusinesses = (searchQuery.trim() ? businesses : shuffledBusinesses).filter((biz) => (biz.status ?? "active") === "active");

  const clientFilteredBusinesses = visibleBusinesses.filter((biz) => {
    // 1. Category Filter
    if (selectedCategory && biz.category !== selectedCategory) {
      return false;
    }

    // 2. Neighborhood Filter
    if (selectedNeighborhood && biz.neighborhood !== selectedNeighborhood) {
      return false;
    }

    // 3. Search Query Filter (name, description, tags, category, neighborhood)
    if (searchQuery.trim()) {
      const q = normalizeSearch(searchQuery);
      const searchable = [biz.name, biz.description, biz.neighborhood, biz.servicesProducts || "",
        searchCategories.find(category => category.slug === biz.category)?.name || biz.category, ...biz.tags];
      if (!searchable.some(value => normalizeSearch(value).includes(q))) {
        return false;
      }
    }

    return true;
  });
  const filteredMapBusinesses = mapBusinesses.filter((biz) => {
    if ((biz.status ?? "active") !== "active") return false;
    if (selectedCategory && biz.category !== selectedCategory) return false;
    if (selectedNeighborhood && biz.neighborhood !== selectedNeighborhood) return false;
    if (searchQuery.trim()) {
      const q = normalizeSearch(searchQuery);
      const searchable = [biz.name, biz.description, biz.neighborhood, biz.servicesProducts || "",
        searchCategories.find(category => category.slug === biz.category)?.name || biz.category, ...biz.tags];
      if (!searchable.some(value => normalizeSearch(value).includes(q))) return false;
    }
    return true;
  });

  const paginationKey = JSON.stringify([searchQuery, selectedCategory, selectedNeighborhood, directoryPageSize]);
  useEffect(() => {
    setPagination({ key: paginationKey, page: 1 });
  }, [paginationKey]);
  const currentPage = pagination.key === paginationKey ? pagination.page : 1;
  const directoryRequestKey = JSON.stringify([paginationKey, currentPage, directorySeed]);
  const directoryPageData = directoryResponse?.key === directoryRequestKey || directoryResponse?.filterKey === paginationKey
    ? directoryResponse.data
    : null;
  const directoryLoadFailed = directoryFailureKey === directoryRequestKey;
  useEffect(() => {
    if (!isPublicDirectoryPage) return;
    let active = true;
    const directoryOptions = {
      page: currentPage,
      pageSize: directoryPageSize,
      orderSeed: directorySeed,
      query: searchQuery,
      category: selectedCategory,
      neighborhood: selectedNeighborhood,
    };
    const cached = loadCachedPublicDirectory(directoryOptions);
    if (cached) {
      setDirectoryResponse({ key: directoryRequestKey, filterKey: paginationKey, data: cached });
      setBusinesses([...cached.featured, ...cached.results]);
      setPortalUnavailable((current) => current.filter((section) => section !== "businesses"));
    }
    const timer = window.setTimeout(() => {
      loadPublicDirectory(directoryOptions).then((data) => {
        if (!active) return;
        setDirectoryResponse({ key: directoryRequestKey, filterKey: paginationKey, data });
        setDirectoryFailureKey("");
        setBusinesses([...data.featured, ...data.results]);
        setPortalUnavailable((current) => current.filter((section) => section !== "businesses"));
      }).catch(() => {
        if (!active) return;
        setDirectoryFailureKey(directoryRequestKey);
        setPortalUnavailable((current) => current.includes("businesses") ? current : [...current, "businesses"]);
      });
    }, searchQuery.trim() ? 180 : 0);
    return () => { active = false; window.clearTimeout(timer); };
  }, [isPublicDirectoryPage, directoryRequestKey, currentPage, directoryPageSize, directorySeed, searchQuery, selectedCategory, selectedNeighborhood, portalAttempt]);

  const filteredBusinesses = isPublicDirectoryPage
    ? directoryPageData ? [...directoryPageData.featured, ...directoryPageData.results] : []
    : clientFilteredBusinesses;
  const directoryHasBusinesses = isMapDirectoryView
    ? filteredMapBusinesses.length > 0
    : filteredBusinesses.length > 0;

  // Featured listings stay in the carousel; regular results come from the current server page.
  const featuredBusinesses = isPublicDirectoryPage
    ? directoryPageData?.featured ?? []
    : filteredBusinesses.filter((business) => business.isFeatured);
  const rotateFeaturedBusinesses = useCallback((excludeIds: string[]) => {
    const randomWords = new Uint32Array(2);
    const seed = window.crypto?.getRandomValues
      ? (window.crypto.getRandomValues(randomWords), (randomWords[0] & 0x1fffff) * 0x100000000 + randomWords[1])
      : Date.now() * 1000 + Math.floor(Math.random() * 1000);
    return loadFeaturedRotation({
      orderSeed: seed,
      query: searchQuery,
      category: selectedCategory,
      neighborhood: selectedNeighborhood,
      excludeIds,
    });
  }, [searchQuery, selectedCategory, selectedNeighborhood]);
  const regularBusinesses = isPublicDirectoryPage
    ? directoryPageData?.results ?? []
    : filteredBusinesses.filter((business) => !business.isFeatured);
  const regularCount = isPublicDirectoryPage ? directoryPageData?.count ?? 0 : regularBusinesses.length;
  const totalPages = isPublicDirectoryPage
    ? directoryPageData?.pages ?? 1
    : Math.max(1, Math.ceil(regularBusinesses.length / directoryPageSize));
  const pagedBusinesses = isPublicDirectoryPage
    ? regularBusinesses
    : regularBusinesses.slice((currentPage - 1) * directoryPageSize, currentPage * directoryPageSize);
  const directoryLoaded = !isPublicDirectoryPage || directoryPageData !== null || directoryLoadFailed;
  const changeDirectoryPage = (page: number) => {
    setPagination({ key: paginationKey, page });
    requestAnimationFrame(() => {
      const heading = document.getElementById("regular-advertisers-title");
      heading?.focus({ preventScroll: true });
      heading?.scrollIntoView({ block: "start", behavior: "instant" });
    });
  };

  // --- Interactive Callback Handlers ---
  const handleRegisterBusiness = async (newBizData: Omit<Business, "id" | "rating" | "reviewsCount" | "isFeatured">) => {
    const newBiz: Business = {
      ...newBizData,
      id: `biz-${Date.now()}`,
      rating: 5.0,
      reviewsCount: 0,
      isFeatured: false, // Standard default listing
      status: "pending"
    };

    await createPublicBusiness(newBiz);
  };

  const handleSubmitReview = async (newReviewData: Omit<Review, "id" | "date">) => {
    await createReview(newReviewData);
  };

  const handleResetFilters = () => {
    setSearchQuery("");
    setSelectedCategory(null);
    setSelectedNeighborhood("");
    if (categorySlug) {
      window.history.pushState({}, "", "/");
      setCurrentPath("/");
    }
  };

  const navigateToCategory = (slug: string | null) => {
    const path = slug ? `/categoria/${slug}/` : "/";
    window.history.pushState({}, "", path);
    setSelectedCategory(slug);
    setCurrentPath(path);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleSaveBackofficeBusiness = async (business: Business) => {
    const savedBusiness = await saveBackofficeBusiness(business);
    setBusinesses((previous) => {
      const exists = previous.some((item) => item.id === savedBusiness.id);
      return exists
        ? previous.map((item) => (item.id === savedBusiness.id ? savedBusiness : item))
        : [savedBusiness, ...previous];
    });
  };

  const handleDeleteBackofficeBusiness = async (business: Business) => {
    await deleteBackofficeBusiness(business);
    setBusinesses((previous) => previous.filter((item) => item.id !== business.id));
  };

  const handleChangeBackofficeBusinessStatus = async (
    business: Business,
    status: NonNullable<Business["status"]>
  ) => {
    const savedBusiness = await changeBackofficeBusinessStatus(business, status);
    setBusinesses((previous) =>
      previous.map((item) => (item.id === savedBusiness.id ? savedBusiness : item))
    );
  };

  if (!isKnownPage) {
    return <main className="flex min-h-screen flex-col items-center justify-center bg-stone-50 px-6 text-center text-slate-900">
      <img src="/assets/brand-logo.svg" alt="Guia Comercial Araraquara" className="mb-10 w-56" />
      <p className="text-sm font-bold tracking-widest text-amber-700">ERRO 404</p>
      <h1 className="mt-3 text-3xl font-bold">Página não encontrada</h1>
      <p className="mt-4 text-stone-600">O endereço pode estar incorreto ou a página não está mais disponível.</p>
      <a href="/" className="mt-8 rounded-xl bg-slate-900 px-6 py-3 font-semibold text-white">Voltar para o início</a>
    </main>;
  }

  if (authenticationUrl) {
    return <main className="flex min-h-screen items-center justify-center bg-slate-100 p-6"><p role="status" className="text-sm font-semibold text-slate-600">Abrindo a área de acesso...</p></main>;
  }

  if (isAdvertiserArea) {
    if (!isSessionChecked) {
      return <div className="flex min-h-screen items-center justify-center bg-slate-100 text-sm font-semibold text-slate-600">Carregando acesso...</div>;
    }
    if (!backofficeSession.is_advertiser) {
      return <Suspense fallback={viewLoading}><AdvertiserLogin notice={advertiserLoginNotice} onLogin={async (username, password) => {
        const session = await loginAdvertiser(username, password);
        setBackofficeSession(session);
        setAdvertiserLoginNotice("");
      }} onExit={() => { window.location.href = "https://guiacomararaquara.com.br/"; }} /></Suspense>;
    }
    return <Suspense fallback={viewLoading}><AdvertiserPortal onSessionExpired={() => {
      setBackofficeSession({ is_authenticated: false, is_backoffice: false, is_advertiser: false, username: "", name: "", email: "" });
      setIsBackofficeAuthenticated(false);
      setAdvertiserLoginNotice("Sua sessão expirou. Entre novamente para continuar.");
    }} onLogout={async () => {
      await logoutBackoffice();
      window.history.replaceState({}, "", "/anunciante/login");
      setCurrentPath("/anunciante/login");
      setBackofficeSession({ is_authenticated: false, is_backoffice: false, is_advertiser: false, username: "", name: "", email: "" });
      setAdvertiserLoginNotice("");
    }} /></Suspense>;
  }

  if (currentPath.startsWith("/backoffice")) {
    if (!isSessionChecked) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
          <div className="flex flex-col items-center">
            <div className="relative">
              <div className="absolute -inset-3 animate-pulse rounded-2xl bg-amber-400/20" />
              <img
                src="/assets/brand-logo.svg"
                alt="Guia Comercial Araraquara"
                className="relative h-auto w-56 rounded-2xl border border-slate-300 bg-white p-2 object-contain shadow-lg"
              />
            </div>
            <div className="mt-6 text-sm font-bold tracking-wide text-slate-800">Carregando Backoffice</div>
            <div className="mt-3 h-1 w-32 overflow-hidden rounded-full bg-slate-300">
              <div className="h-full w-1/2 animate-pulse rounded-full bg-slate-800" />
            </div>
            <div className="mt-3 text-xs text-slate-500">Guia Comercial Araraquara</div>
          </div>
        </div>
      );
    }
    if (!isBackofficeAuthenticated) {
      return (
        <Suspense fallback={viewLoading}><BackofficeLogin
          onLogin={async (username, password) => {
            const session = await loginBackoffice(username, password);
            setBackofficeSession(session);
            setIsBackofficeAuthenticated(true);
          }}
          onExit={() => {
            window.location.href = "https://guiacomararaquara.com.br/";
          }}
        /></Suspense>
      );
    }
    return (
      <Suspense fallback={viewLoading}><Backoffice
        onSaveBusiness={handleSaveBackofficeBusiness}
        onChangeBusinessStatus={handleChangeBackofficeBusinessStatus}
        onDeleteBusiness={handleDeleteBackofficeBusiness}
        onBusinessCreated={(business) => {
          setBusinesses(previous => [business, ...previous.filter(item => item.id !== business.id)]);
        }}
        session={backofficeSession}
        onExit={async () => {
          window.location.href = "https://guiacomararaquara.com.br/";
        }}
        onLogout={async () => {
          await logoutBackoffice();
          setIsBackofficeAuthenticated(false);
          setBackofficeSession({
            is_authenticated: false, is_backoffice: false, username: "", name: "", email: ""
          });
          window.location.href = "https://guiacomararaquara.com.br/";
        }}
      /></Suspense>
    );
  }

  if (businessSlug) {
    if (!isPortalLoaded) return viewLoading;
    if (portalUnavailable.includes("businesses")) return <main className="min-h-screen bg-stone-50 p-6"><PortalStatus loading={false} unavailable={portalUnavailable} onRetry={retryPortal} /></main>;
    if (publicBusiness) return <><PortalStatus loading={false} unavailable={portalUnavailable} onRetry={retryPortal} /><BusinessLandingPage business={publicBusiness} reviews={reviews} coupons={coupons} reviewsUnavailable={portalUnavailable.includes("reviews")} onSubmitReview={handleSubmitReview} /></>;
    return <main className="min-h-screen bg-stone-50 p-8 text-center"><h1 className="text-2xl font-bold">Empresa não encontrada</h1><p className="mt-4">Esta empresa não está publicada neste endereço.</p><a href="/" className="mt-6 inline-block underline">Voltar ao guia</a></main>;
  }

  if (currentTenantSubdomain) {
    const tenantBusiness = businesses.find(
      (business) => business.publicSubdomain === currentTenantSubdomain && hasBusinessPage(business) && (business.status ?? "active") === "active"
    );
    if (!isPortalLoaded) {
      return <div className="flex min-h-screen items-center justify-center bg-stone-50 text-sm font-bold text-stone-600">Carregando pagina da empresa...</div>;
    }
    if (portalUnavailable.includes("businesses")) {
      return <main className="min-h-screen bg-stone-50 p-6"><PortalStatus loading={false} unavailable={portalUnavailable} onRetry={retryPortal} /></main>;
    }
    if (tenantBusiness) {
      return <><PortalStatus loading={false} unavailable={portalUnavailable} onRetry={retryPortal} /><BusinessLandingPage business={tenantBusiness} reviews={reviews} coupons={coupons} reviewsUnavailable={portalUnavailable.includes("reviews")} onSubmitReview={handleSubmitReview} /></>;
    }
    return (
      <main className="flex min-h-screen items-center justify-center bg-stone-50 p-6 text-center">
        <div className="max-w-md rounded-2xl border border-stone-200 bg-white p-8 shadow-sm">
          <h1 className="text-xl font-extrabold text-stone-900">Empresa não encontrada</h1>
          <p className="mt-3 text-sm leading-relaxed text-stone-600">Não encontramos uma empresa publicada neste endereço. Confira se o nome foi digitado corretamente ou procure a empresa no guia.</p>
          <p className="mt-3 break-all text-sm font-medium text-stone-700">Endereço consultado: {currentTenantSubdomain}</p>
          <a href="https://guiacomararaquara.com.br" className="mt-6 inline-flex rounded-xl bg-stone-900 px-4 py-3 text-sm font-bold text-white">Encontrar empresas no guia</a>
        </div>
      </main>
    );
  }

  return (
    <div className={`min-h-screen bg-stone-50/20 text-stone-900 flex flex-col font-sans selection:bg-amber-150 selection:text-amber-900 ${isStickySearchVisible ? "pb-24" : ""}`}>
      
      {/* 1. Navigation Header */}
      <Header
        onOpenRegisterModal={() => setIsRegisterModalOpen(true)}
        activeSection={isEventsPage ? "eventos" : activeSection}
        setActiveSection={setActiveSection}
      />

      {!isEventsPage && <>
      {/* 2. Category Grid */}
      <PortalStatus loading={!isPortalLoaded || !directoryLoaded} unavailable={portalUnavailable} onRetry={retryPortal} />
      <CategoryList
        selectedCategory={selectedCategory}
        setSelectedCategory={navigateToCategory}
      />

      {/* 4. Main Directory Listings Container */}
      <main id="comercios" className="mx-auto w-full max-w-7xl px-4 py-3 sm:px-6 sm:py-4 lg:px-8 flex-1">
        
        {/* Section Heading with Filters bar */}
        <div className={`flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 ${(selectedCategory || selectedNeighborhood || searchQuery) ? "mb-2" : "mb-0"}`}>
          {/* Active Filtering Pills */}
          {(selectedCategory || selectedNeighborhood || searchQuery) && (
            <button
              onClick={handleResetFilters}
              className="flex items-center space-x-1.5 self-start sm:self-auto rounded-xl border border-stone-200 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50 transition-all cursor-pointer shadow-xs"
              id="reset-all-filters"
            >
              <SlidersHorizontal className="h-3.5 w-3.5 text-stone-400" />
              <span>Limpar Filtros</span>
            </button>
          )}
        </div>

        <div className="mb-2 flex items-center justify-between gap-2" role="group" aria-label="Visualizacao dos anunciantes">
          {directoryView === 'list' && featuredBusinesses.length > 0
            ? <>
              <div className="gca-featured-title-row flex min-w-0 shrink-0 items-center gap-2">
                <Sparkles className="hidden h-4 w-4 shrink-0 text-amber-500 sm:block" aria-hidden="true" />
                <h3 className="min-w-0 text-[11px] font-extrabold uppercase tracking-wide text-amber-800 sm:text-xs">Anunciantes em destaque</h3>
              </div>
            </>
            : <span className="sm:hidden" />}
          <div className="ml-auto flex shrink-0 gap-1.5">
          <button type="button" id="directory-list-view" aria-pressed={directoryView === 'list'} onClick={() => chooseDirectoryView('list')} className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-semibold transition-colors ${directoryView === 'list' ? 'border border-stone-300 bg-stone-100 text-stone-900' : 'border border-stone-200 bg-white text-stone-600 hover:bg-stone-50'}`}><List size={14} aria-hidden="true" />Lista</button>
          {mapFeatureEnabled && <button type="button" id="directory-map-view" aria-pressed={directoryView === 'map'} onClick={() => chooseDirectoryView('map')} className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-2.5 text-xs font-semibold transition-colors ${directoryView === 'map' ? 'border border-amber-300 bg-amber-100 text-amber-950' : 'border border-stone-200 bg-white text-stone-600 hover:bg-stone-50'}`}>
            <MapPin size={14} aria-hidden="true" />Mapa <span className="gca-new-label">Novo</span>
          </button>}
          </div>
        </div>
        {mapFeatureEnabled && directoryView === 'map' && <Suspense fallback={<div role="status" className="py-8 text-center text-sm text-stone-500">Carregando anunciantes...</div>}><AdvertiserMap businesses={filteredMapBusinesses} onOpenDetails={openMapBusinessDetails} startNearMe={nearbyRequested} onNearMe={() => updateDirectoryUrl('/mapa/perto-de-mim/')} /></Suspense>}
        {directoryView === 'list' && <>
        {/* --- Featured Row / Gold Level Listings --- */}
        {featuredBusinesses.length > 0 && (
          <div className="mb-8">
            <div className="hidden">
              <Sparkles className="h-4.5 w-4.5 text-amber-500 animate-pulse fill-amber-500/20" />
              <h3 className="font-display text-xs font-extrabold uppercase tracking-wider text-amber-700">
                Anunciantes em destaque
              </h3>
              <h3 className="hidden">
                Parceiros em Destaque ⭐
              </h3>
            </div>
            
            <FeaturedCarousel businesses={featuredBusinesses} onLoadMore={rotateFeaturedBusinesses} onOpenDetails={setSelectedBusinessForModal} />
            <FeaturedAdvertiserCTA />
          </div>
        )}

        {/* --- Standard Listings Grid --- */}
        {regularBusinesses.length > 0 ? (
          <div>
            <h3 id="regular-advertisers-title" tabIndex={-1} className="sr-only">Anunciantes do guia</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
              {pagedBusinesses.map((biz) => (
                <BusinessCard
                  key={biz.id}
                  business={biz}
                  onOpenDetails={setSelectedBusinessForModal}
                />
              ))}
              <AdvertiserInvitations count={pagedBusinesses.length} onRegister={() => setIsRegisterModalOpen(true)} />
            </div>
            <p className="mt-4 text-center text-xs text-stone-500">Exibindo {(currentPage - 1) * directoryPageSize + 1}–{Math.min(currentPage * directoryPageSize, regularCount)} de {regularCount} anunciantes</p>
            <AdvertiserPagination page={currentPage} total={totalPages} onChange={changeDirectoryPage} />
            <a href="/eventos/" id="directory-events-link" className="mt-5 flex min-h-12 items-center justify-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-900 sm:hidden">
              <Calendar size={18} aria-hidden="true" />Ver eventos e feiras<ArrowRight size={16} aria-hidden="true" />
            </a>
          </div>
        ) : null}

        </>}
        {/* --- Empty State Notice --- */}
        {isPortalLoaded && directoryLoaded && !portalUnavailable.includes("businesses") && !directoryHasBusinesses && (
          <div className="text-center py-20 px-6 rounded-3xl border-2 border-dashed border-stone-200 bg-white max-w-xl mx-auto my-8">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-amber-50 text-amber-500 mx-auto mb-6">
              <Store className="h-7 w-7" />
            </div>
            
            <h3 className="font-display text-xl font-bold text-stone-900 tracking-tight">
              Nenhum comércio encontrado
            </h3>
            <p className="mt-2.5 text-xs text-stone-500 leading-relaxed max-w-sm mx-auto">
              {categorySlug
                ? "Ainda não temos empresas publicadas nesta categoria em Araraquara. Consulte outra categoria ou volte ao catálogo completo."
                : "Não encontramos resultados para a busca selecionada em Araraquara. Tente redefinir os termos ou buscar em bairros vizinhos."}
            </p>

            <div className="mt-6 flex flex-col sm:flex-row items-center justify-center gap-3">
              <button
                onClick={handleResetFilters}
                className="w-full sm:w-auto rounded-xl bg-stone-900 px-5 py-2.5 text-xs font-semibold text-white hover:bg-stone-800 transition-all cursor-pointer"
                id="empty-state-reset"
              >
                Resetar Filtros
              </button>
              <button
                onClick={() => setIsRegisterModalOpen(true)}
                className="w-full sm:w-auto rounded-xl border border-stone-200 bg-stone-50 px-5 py-2.5 text-xs font-semibold text-stone-700 hover:bg-stone-100 transition-all cursor-pointer"
                id="empty-state-register"
              >
                Cadastrar Empresa
              </button>
            </div>
          </div>
        )}

      </main>

      {/* 5. Coupons Section */}
      {isPortalLoaded && !portalUnavailable.includes("coupons") && <CouponSection
        coupons={coupons}
        businesses={isMapDirectoryView ? mapBusinesses : businesses}
        onOpenBusinessDetails={isMapDirectoryView ? openMapBusinessDetails : openCouponBusinessDetails}
      />}

      </>}

      {isEventsPage && <main className="flex-1">
        <PortalStatus loading={!isPortalLoaded} unavailable={portalUnavailable.filter(section => section === "events")} onRetry={retryPortal} />
        {isPortalLoaded && !portalUnavailable.includes("events") && <EventSection events={events} />}
      </main>}

      {!isEventsPage && <>

      {/* 7. Useful Phone Numbers List */}
      {isPortalLoaded && !portalUnavailable.includes("usefulNumbers") && <UsefulNumbersSection numbers={usefulNumbers} />}

      </>}

      {/* 8. Elegant Footer */}
      {!isEventsPage && <div className="mx-auto w-full max-w-7xl px-4 py-12 sm:px-6 lg:px-8"><Faq profile="public" /></div>}
      <Footer />

      {isStickySearchVisible && !isEventsPage && <StickySearchBar
        searchQuery={searchQuery}
        setSearchQuery={setSearchQuery}
        selectedNeighborhood={selectedNeighborhood}
        setSelectedNeighborhood={setSelectedNeighborhood}
        isDirectoryPage={isPublicDirectoryPage}
      />}

      {/* --- BUSINESS DETAILED VIEW MODAL --- */}
      {selectedBusinessForModal && (
        <BusinessModal
          business={selectedBusinessForModal}
          reviews={reviews}
          reviewsUnavailable={portalUnavailable.includes("reviews")}
          coupons={coupons}
          onClose={closeBusinessDetails}
          onSubmitReview={handleSubmitReview}
        />
      )}

      {/* --- ADD NEW BUSINESS FORM MODAL --- */}
      {isRegisterModalOpen && (
        <Suspense fallback={viewLoading}><BusinessFormModal
          onClose={() => setIsRegisterModalOpen(false)}
          onSubmit={handleRegisterBusiness}
        /></Suspense>
      )}

    </div>
  );
}
