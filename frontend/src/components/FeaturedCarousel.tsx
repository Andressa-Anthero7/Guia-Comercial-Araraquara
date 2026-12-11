import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, LoaderCircle, Pause, Play } from "lucide-react";
import type { Business } from "../types";
import { BusinessCard } from "./BusinessCard";

export function FeaturedCarousel({ businesses, onLoadMore, onOpenDetails }: {
  businesses: Business[];
  onLoadMore: (excludeIds: string[]) => Promise<Business[]>;
  onOpenDetails: (business: Business) => void;
}) {
  const track = useRef<HTMLDivElement>(null);
  const itemsRef = useRef(businesses);
  const buffer = useRef<Business[]>([]);
  const positionRef = useRef(0);
  const requestRevision = useRef(0);
  const rotationLock = useRef(false);
  const scrollLock = useRef(false);
  const scrollFinish = useRef<(() => void) | null>(null);
  const pendingScroll = useRef<{ index: number; behavior: ScrollBehavior } | null>(null);
  const touchStartX = useRef<number | null>(null);
  const touchStartIndex = useRef(0);
  const [items, setItems] = useState(businesses);
  const [position, setPosition] = useState(0);
  const [scrollRevision, setScrollRevision] = useState(0);
  const [paused, setPaused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [keyboardFocused, setKeyboardFocused] = useState(false);
  const [touching, setTouching] = useState(false);
  const [loading, setLoading] = useState(false);
  const [sliding, setSliding] = useState(false);
  const [rotationError, setRotationError] = useState("");

  const visibleCardCount = useCallback(() => {
    const element = track.current;
    const card = element?.firstElementChild as HTMLElement | null | undefined;
    if (!element || !card) return 1;
    const gap = Number.parseFloat(getComputedStyle(element).columnGap) || 0;
    const stride = card.getBoundingClientRect().width + gap;
    return Math.max(1, Math.floor((element.clientWidth + gap + 1) / stride));
  }, []);

  const strideWidth = useCallback(() => {
    const element = track.current;
    const card = element?.firstElementChild as HTMLElement | null | undefined;
    if (!element || !card) return 0;
    return card.getBoundingClientRect().width + (Number.parseFloat(getComputedStyle(element).columnGap) || 0);
  }, []);

  const requestPosition = useCallback((index: number, behavior: ScrollBehavior) => {
    positionRef.current = index;
    if (behavior === "smooth") {
      scrollLock.current = true;
      setSliding(true);
    }
    pendingScroll.current = { index, behavior };
    setPosition(index);
    setScrollRevision(revision => revision + 1);
  }, []);

  useLayoutEffect(() => {
    const pending = pendingScroll.current;
    const element = track.current;
    const stride = strideWidth();
    if (!pending || !element || !stride) return;
    if (pending.behavior === "smooth") {
      scrollFinish.current?.();
      const originalSnap = element.style.scrollSnapType;
      element.style.scrollSnapType = "none";
      let timeout = 0;
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        window.clearTimeout(timeout);
        element.removeEventListener("scrollend", finish);
        element.style.scrollSnapType = originalSnap;
        scrollLock.current = false;
        scrollFinish.current = null;
        setSliding(false);
      };
      scrollFinish.current = finish;
      element.addEventListener("scrollend", finish, { once: true });
      timeout = window.setTimeout(finish, 1200);
      element.scrollTo({ left: pending.index * stride, behavior: pending.behavior });
    } else {
      element.scrollTo({ left: pending.index * stride, behavior: pending.behavior });
      scrollLock.current = false;
      setSliding(false);
    }
    pendingScroll.current = null;
  }, [items, position, scrollRevision, strideWidth]);

  useEffect(() => () => { scrollFinish.current?.(); }, []);

  useEffect(() => {
    requestRevision.current += 1;
    rotationLock.current = false;
    itemsRef.current = businesses;
    buffer.current = [];
    positionRef.current = 0;
    pendingScroll.current = { index: 0, behavior: "instant" };
    setItems(businesses);
    setPosition(0);
    setLoading(false);
    setRotationError("");
  }, [businesses]);

  const ensureCapacity = useCallback(async (required: number, revision: number) => {
    let nextItems = itemsRef.current;
    let nextBuffer = buffer.current;
    let changed = false;
    while (nextItems.length < required) {
      if (!nextBuffer.length) {
        const excluded = [...nextItems, ...nextBuffer].map(item => item.id);
        const batch = await onLoadMore(excluded);
        if (revision !== requestRevision.current) return;
        const knownIds = new Set(excluded);
        nextBuffer = batch.filter(item => !knownIds.has(item.id));
        if (!nextBuffer.length) throw new Error("No more featured advertisers");
      }
      const amount = Math.min(required - nextItems.length, nextBuffer.length);
      nextItems = [...nextItems, ...nextBuffer.slice(0, amount)];
      nextBuffer = nextBuffer.slice(amount);
      changed = true;
    }
    if (changed) {
      itemsRef.current = nextItems;
      buffer.current = nextBuffer;
      setItems(nextItems);
    }
  }, [onLoadMore]);

  const preloadNext = useCallback(async () => {
    if (rotationLock.current) return;
    const required = positionRef.current + visibleCardCount() + 1;
    if (itemsRef.current.length >= required) return;
    rotationLock.current = true;
    const revision = requestRevision.current;
    if (buffer.current.length < required - itemsRef.current.length) setLoading(true);
    try {
      await ensureCapacity(required, revision);
      if (revision === requestRevision.current) setRotationError("");
    } catch {
      if (revision === requestRevision.current) setRotationError("Não foi possível carregar mais anunciantes. Tente novamente.");
    } finally {
      if (revision === requestRevision.current) {
        setLoading(false);
        rotationLock.current = false;
      }
    }
  }, [ensureCapacity, visibleCardCount]);

  const advance = useCallback(async (direction: -1 | 1) => {
    if (rotationLock.current || scrollLock.current) return;
    const target = positionRef.current + direction;
    if (target < 0) return;
    if (direction < 0) {
      setRotationError("");
      requestPosition(target, window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth");
      return;
    }

    rotationLock.current = true;
    const revision = requestRevision.current;
    const required = target + visibleCardCount();
    const needsNetwork = itemsRef.current.length < required && buffer.current.length < required - itemsRef.current.length;
    if (needsNetwork) setLoading(true);
    setRotationError("");
    try {
      await ensureCapacity(required, revision);
      if (revision !== requestRevision.current || itemsRef.current.length < required) return;

      let nextItems = itemsRef.current;
      let nextPosition = target;
      if (target >= 18) {
        const removeCount = target - 6;
        nextItems = nextItems.slice(removeCount);
        nextPosition = target - removeCount;
        itemsRef.current = nextItems;
        setItems(nextItems);
      }
      requestPosition(nextPosition, window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth");
    } catch {
      if (revision === requestRevision.current) setRotationError("Não foi possível carregar mais anunciantes. Tente novamente.");
    } finally {
      if (revision === requestRevision.current) {
        setLoading(false);
        rotationLock.current = false;
      }
    }
  }, [ensureCapacity, requestPosition, visibleCardCount]);

  const handleTrackScroll = useCallback(() => {
    const element = track.current;
    const stride = strideWidth();
    if (!element || !stride) return;
    const maximumPosition = Math.max(0, itemsRef.current.length - visibleCardCount());
    const nextPosition = Math.min(maximumPosition, Math.max(0, Math.round(element.scrollLeft / stride)));
    if (nextPosition !== positionRef.current) {
      positionRef.current = nextPosition;
      setPosition(nextPosition);
      setRotationError("");
    }
    const required = nextPosition + visibleCardCount() + 1;
    if (!rotationLock.current && itemsRef.current.length < required) void preloadNext();
  }, [preloadNext, strideWidth, visibleCardCount]);

  useEffect(() => {
    if (paused || hovered || keyboardFocused || touching || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(() => {
      if (!document.hidden) void advance(1);
    }, 6000);
    return () => window.clearInterval(timer);
  }, [advance, paused, hovered, keyboardFocused, touching]);

  return <section aria-label="Anunciantes em destaque" aria-roledescription="carrossel" aria-busy={loading || sliding} data-featured-carousel className="flex flex-col" onPointerEnter={event => {
    if (event.pointerType === "mouse" && window.matchMedia("(hover: hover)").matches) setHovered(true);
  }} onPointerLeave={event => { if (event.pointerType === "mouse") setHovered(false); }}
  onTouchStart={event => {
    if (scrollLock.current) {
      const element = track.current;
      if (element) element.scrollTo({ left: element.scrollLeft, behavior: "instant" });
      scrollFinish.current?.();
    }
    const point = event.touches[0];
    if (point) {
      touchStartX.current = point.clientX;
      const element = track.current;
      const stride = strideWidth();
      touchStartIndex.current = element && stride ? Math.max(0, Math.round(element.scrollLeft / stride)) : positionRef.current;
    }
    setTouching(true);
    setKeyboardFocused(false);
  }}
  onTouchEnd={event => {
    const startX = touchStartX.current;
    touchStartX.current = null;
    setTouching(false);
    const endX = event.changedTouches[0]?.clientX;
    if (startX === null || endX === undefined) return;
    const delta = startX - endX;
    const threshold = Math.max(44, Math.min(80, (track.current?.clientWidth ?? 0) * 0.18));
    if (Math.abs(delta) < threshold) return;
    const direction: -1 | 1 = delta > 0 ? 1 : -1;
    const target = touchStartIndex.current + direction;
    if (target < 0) return;
    const maxPosition = Math.max(0, itemsRef.current.length - visibleCardCount());
    if (target <= maxPosition) {
      requestPosition(target, window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth");
    } else {
      positionRef.current = touchStartIndex.current;
      void advance(direction);
    }
  }}
  onTouchCancel={() => { touchStartX.current = null; setTouching(false); }}
  onFocusCapture={event => setKeyboardFocused(event.target.matches(":focus-visible"))}
  onBlurCapture={event => { if (!event.currentTarget.contains(event.relatedTarget)) setKeyboardFocused(false); }}>
    <div data-carousel-controls className="order-2 mt-3 flex items-center justify-between gap-2 sm:order-1 sm:mt-0 sm:mb-3">
      <p role={loading || rotationError ? "status" : undefined} aria-live="polite" className="text-xs text-stone-500">{rotationError || (loading ? "Carregando próximos anunciantes..." : "Conheça os destaques do Guia")}</p>
      <div className="flex gap-2">
        <button type="button" aria-label="Destaque anterior" disabled={position === 0 || loading || sliding} onClick={() => void advance(-1)} className="flex h-11 w-11 items-center justify-center rounded-lg border border-stone-200 bg-white disabled:cursor-not-allowed disabled:opacity-45"><ChevronLeft size={18} /></button>
        <button type="button" aria-label={paused ? "Retomar destaques" : "Pausar destaques"} aria-pressed={paused} onClick={() => setPaused(!paused)} className="flex h-11 w-11 items-center justify-center rounded-lg border border-stone-200 bg-white">{paused ? <Play size={16} /> : <Pause size={16} />}</button>
        <button type="button" aria-label="Próximo destaque" disabled={loading || sliding} onClick={() => void advance(1)} className="flex h-11 w-11 items-center justify-center rounded-lg border border-stone-200 bg-white disabled:cursor-wait disabled:opacity-65">{loading || sliding ? <LoaderCircle className="animate-spin" size={18} /> : <ChevronRight size={18} />}</button>
      </div>
    </div>
    <div ref={track} onScroll={handleTrackScroll} data-carousel-track className="order-1 sm:order-2 flex snap-x snap-mandatory touch-pan-y gap-5 overflow-x-auto pb-3 [&>div]:shrink-0 [&>div]:snap-start">
      {items.map((business, index) => <div key={`${business.id}-${index}`} className="flex w-full shrink-0 snap-start flex-col sm:w-[calc((100%_-_20px)/2)] lg:w-[calc((100%_-_40px)/3)] [&>div]:h-full">
        <BusinessCard business={business} onOpenDetails={onOpenDetails} />
      </div>)}
    </div>
  </section>;
}

