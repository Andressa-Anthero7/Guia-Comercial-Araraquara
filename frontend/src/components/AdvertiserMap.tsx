import { useEffect, useMemo, useRef, useState } from 'react';
import { LocateFixed, MapPin, Minus, Navigation, Plus, Star } from 'lucide-react';
import type { Business } from '../types';
import { API_ORIGIN } from '../api';
import { addressKey, distanceKm, formatDistance, loadGoogleMaps, type Point } from '../utils/businessMap';
import { businessViewUrl, hasBusinessPage } from '../utils/organicSearch';
import { businessMapCluster, businessMapMarker, layoutMapMarkers } from '../utils/businessMapMarker';

// Memory only: visitor positions are never persisted or sent to the server.
const LOCATION_CACHE_KEY = 'gca-map-locations-v1';
const locations = new Map<string, Point | null>();
try {
  const cached = JSON.parse(window.sessionStorage.getItem(LOCATION_CACHE_KEY) ?? '[]') as [string, Point | null][];
  if (Array.isArray(cached)) for (const [key, point] of cached) {
    if (typeof key === 'string' && (point === null || (Number.isFinite(point?.lat) && Number.isFinite(point?.lng)))) locations.set(key, point);
  }
} catch { /* Storage may be unavailable; the network response remains usable. */ }

function persistLocations() {
  try { window.sessionStorage.setItem(LOCATION_CACHE_KEY, JSON.stringify([...locations.entries()])); }
  catch { /* Storage may be unavailable or full; the in-memory cache remains usable. */ }
}
const CITY = { lat: -21.79472, lng: -48.17602 };

export function AdvertiserMap({ businesses, onOpenDetails, startNearMe, onNearMe }: { businesses: Business[]; onOpenDetails: (business: Business) => void; startNearMe: boolean; onNearMe: () => void }) {
  const host = useRef<HTMLDivElement>(null);
  const map = useRef<google.maps.Map | null>(null);
  const markers = useRef<(google.maps.Marker | google.maps.OverlayView)[]>([]);
  const popup = useRef<google.maps.InfoWindow | null>(null);
  const [ready, setReady] = useState(false);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);
  const [loading, setLoading] = useState(true);
  const [position, setPosition] = useState<Point | null>(null);
  const [radiusKm, setRadiusKm] = useState(3);
  const [accuracy, setAccuracy] = useState(0);
  const [locationSource, setLocationSource] = useState<'device' | 'manual'>('device');
  const [adjustingLocation, setAdjustingLocation] = useState(false);
  const [locating, setLocating] = useState(false);
  const [locationError, setLocationError] = useState('');
  const [limit, setLimit] = useState(20);
  const [selected, setSelected] = useState<string | null>(null);
  const active = useRef(true);
  const autoStartHandled = useRef(false);
  const signature = businesses.map(addressKey).sort().join('|');
  const source = useRef(businesses);
  source.current = businesses;

  useEffect(() => {
    active.current = true;
    let stopped = false;
    setError('');
    (async () => {
      try {
        const response = await fetch(`${API_ORIGIN}/api/map/config/`);
        if (!response.ok) throw new Error('Mapa indisponível no momento.');
        const config = await response.json();
        if (!config.key) throw new Error('Mapa indisponível no momento.');
        await loadGoogleMaps(config.key);
        if (stopped || !host.current) return;
        const initialZoom = host.current.clientWidth < 640 ? 11 : 12;
        map.current = new google.maps.Map(host.current, { center: CITY, zoom: initialZoom, minZoom: 11, maxZoom: 20, mapTypeControl: false, streetViewControl: false, gestureHandling: 'cooperative', ...(config.mapId ? { mapId: config.mapId } : {}) });
        popup.current = new google.maps.InfoWindow();
        setReady(true);
      } catch (e) { if (!stopped) setError((e as Error).message); }
    })();
    return () => { stopped = true; active.current = false; markers.current.forEach(m => m.setMap(null)); popup.current?.close(); map.current = null; };
  }, [retry]);

  useEffect(() => {
    if (!ready) return;
    const controller = new AbortController();
    setLoading(true);
    setLimit(20);
    const pending = source.current.filter(b => !locations.has(addressKey(b)));
    (async () => {
      try {
        const batches: Business[][] = [];
        for (let i = 0; i < pending.length; i += 100) batches.push(pending.slice(i, i + 100));
        for (let i = 0; i < batches.length; i += 3) {
          const responses = await Promise.all(batches.slice(i, i + 3).map(async batch => {
            const response = await fetch(`${API_ORIGIN}/api/map/locations/?ids=${batch.map(b => encodeURIComponent(b.id)).join(',')}`, { signal: controller.signal });
            if (!response.ok) throw new Error('Algumas localizações não puderam ser carregadas. Tente novamente.');
            return { batch, data: await response.json() };
          }));
          if (controller.signal.aborted) return;
          for (const { batch, data } of responses) for (const b of batch) locations.set(addressKey(b), data.locations[b.id] ?? null);
          persistLocations();
          setRevision(v => v + 1);
        }
      } catch (e) { if (!controller.signal.aborted) setError((e as Error).message); }
      finally { if (!controller.signal.aborted) setLoading(false); }
    })();
    return () => controller.abort();
  }, [signature, ready, retry]);

  const mapped = useMemo(() => businesses.flatMap(b => {
    const point = locations.get(addressKey(b));
    return point ? [{ business: b, point, distance: position ? distanceKm(position, point) : null }] : [];
  }).sort((a, b) => position ? a.distance! - b.distance! || a.business.name.localeCompare(b.business.name) : Number(b.business.planType === 'paid') - Number(a.business.planType === 'paid') || a.business.name.localeCompare(b.business.name)), [signature, revision, position]);
  const nearby = useMemo(() => position ? mapped.filter(item => item.distance !== null && item.distance <= radiusKm) : mapped, [mapped, position, radiusKm]);
  const visibleBusinesses = position ? nearby : mapped;
  const unresolved = businesses.filter(b => locations.has(addressKey(b)) && !locations.get(addressKey(b))).length;

  useEffect(() => {
    if (!ready || !map.current) return;
    const currentMap = map.current;
    const bounds = new google.maps.LatLngBounds();
    const mapBusinesses = position && !adjustingLocation ? nearby : mapped;
    mapBusinesses.forEach(({ point }) => bounds.extend(point));
    if (position && !adjustingLocation) bounds.extend(position);
    else {
      bounds.extend({ lat: -21.820793, lng: -48.202183 });
      bounds.extend({ lat: -21.719207, lng: -48.082817 });
    }

    const clearMarkers = () => {
      markers.current.forEach(marker => { google.maps.event.clearInstanceListeners(marker); marker.setMap(null); });
      markers.current = [];
    };
    const redrawMarkers = () => {
      clearMarkers();
      popup.current?.close();
      const zoom = currentMap.getZoom() ?? 13;
      const visibleBounds = currentMap.getBounds();
      const placements = layoutMapMarkers(mapBusinesses, zoom, currentMap.getDiv().clientWidth < 640).sort((a, b) => {
        const paidA = a.kind === 'cluster' ? Number(a.paidCount > 0) : Number(a.business.planType === 'paid');
        const paidB = b.kind === 'cluster' ? Number(b.paidCount > 0) : Number(b.business.planType === 'paid');
        return paidB - paidA || Number(visibleBounds?.contains(b.point)) - Number(visibleBounds?.contains(a.point));
      });
      for (const placement of placements) {
        if (placement.kind === 'cluster') {
          const nextZoom = placement.scope === 'region' ? 15 : Math.min(17, zoom + 2);
          markers.current.push(businessMapCluster(currentMap, placement, () => {
            popup.current?.close();
            currentMap.panTo(placement.point);
            currentMap.setZoom(nextZoom);
          }, currentMap.getDiv().clientWidth < 640, zoom));
          continue;
        }
        const { business, point, offsetX, offsetY } = placement;
        markers.current.push(businessMapMarker(currentMap, point, business, () => {
          setSelected(business.id);
          const box = document.createElement('div');
          const name = document.createElement('strong'); name.textContent = business.name; box.append(name);
          const address = document.createElement('p'); address.textContent = `${business.address} — ${business.neighborhood}`; box.append(address);
          const button = document.createElement('button'); button.textContent = 'Ver anunciante'; button.style.cssText = 'padding:8px;color:#92400e;font-weight:700';
          button.onclick = () => { if (hasBusinessPage(business)) window.location.assign(businessViewUrl(business)); else onOpenDetails(business); }; box.append(button);
          popup.current?.setContent(box); popup.current?.setPosition(point); popup.current?.open({ map: currentMap });
        }, offsetX, offsetY, zoom));
      }
      if (position && !adjustingLocation) {
        markers.current.push(new google.maps.Marker({ map: currentMap, position, title: 'Sua localização aproximada', icon: { path: google.maps.SymbolPath.CIRCLE, scale: 9, fillColor: '#2563eb', fillOpacity: 1, strokeColor: '#fff', strokeWeight: 3 }, zIndex: 10 }));
      }
    };

    let initialDrawn = false;
    let zoomPending = false;
    let zoomRedrawFrame = 0;
    const zoomListener = currentMap.addListener('zoom_changed', () => {
      if (!initialDrawn) return;
      zoomPending = true;
      if (!zoomRedrawFrame) zoomRedrawFrame = window.requestAnimationFrame(() => {
        zoomRedrawFrame = 0;
        if (!initialDrawn || !zoomPending) return;
        zoomPending = false;
        redrawMarkers();
      });
    });
    const idleListener = currentMap.addListener('idle', () => {
      if (!initialDrawn) {
        initialDrawn = true;
        redrawMarkers();
      } else if (zoomPending) {
        if (zoomRedrawFrame) window.cancelAnimationFrame(zoomRedrawFrame);
        zoomRedrawFrame = 0;
        zoomPending = false;
        redrawMarkers();
      }
    });
    if (position && !adjustingLocation && !nearby.length) {
      currentMap.setCenter(position);
      currentMap.setZoom(16);
    } else if (position && !adjustingLocation) currentMap.fitBounds(bounds, 50);
    const fallbackDraw = window.setTimeout(() => {
      if (initialDrawn) return;
      initialDrawn = true;
      redrawMarkers();
    }, 1000);
    return () => {
      window.clearTimeout(fallbackDraw);
      if (zoomRedrawFrame) window.cancelAnimationFrame(zoomRedrawFrame);
      google.maps.event.removeListener(zoomListener);
      google.maps.event.removeListener(idleListener);
      clearMarkers();
    };
  }, [ready, mapped, nearby, position, adjustingLocation, onOpenDetails]);

  useEffect(() => {
    if (!ready || !map.current || !adjustingLocation) return;
    const currentMap = map.current;
    const previousCursor = currentMap.getDiv().style.cursor;
    currentMap.getDiv().style.cursor = 'crosshair';
    const clickListener = currentMap.addListener('click', event => {
      if (!event.latLng) return;
      setPosition({ lat: event.latLng.lat(), lng: event.latLng.lng() });
      setAccuracy(0);
      setLocationSource('manual');
      setAdjustingLocation(false);
      setLocationError('');
      setLimit(20);
    });
    return () => {
      currentMap.getDiv().style.cursor = previousCursor;
      google.maps.event.removeListener(clickListener);
    };
  }, [ready, adjustingLocation]);

  function locateUser() {
    setLocationError('');
    if (!navigator.geolocation) { setLocating(false); setLocationError('Seu navegador não oferece localização. Escolha seu ponto no mapa.'); return; }
    setLocating(true);
    try {
      navigator.geolocation.getCurrentPosition(p => {
        if (!active.current) return;
        setPosition({ lat: p.coords.latitude, lng: p.coords.longitude }); setAccuracy(p.coords.accuracy); setLocationSource('device'); setAdjustingLocation(false); setLocating(false); setLimit(20);
      }, e => {
        if (!active.current) return;
        setLocating(false);
        setLocationError(e.code === 1 ? 'Permissão de localização negada. Libere nas configurações do navegador ou escolha seu ponto no mapa.' : e.code === 3 ? 'A localização demorou para responder. Tente novamente ou escolha seu ponto no mapa.' : 'Sua localização está indisponível. Tente novamente ou escolha seu ponto no mapa.');
      }, { enableHighAccuracy: true, timeout: 20000, maximumAge: 0 });
    } catch {
      setLocating(false);
      setLocationError('Não foi possível iniciar a localização do aparelho. Escolha seu ponto no mapa.');
    }
  }

  useEffect(() => {
    if (!startNearMe) {
      autoStartHandled.current = false;
      return;
    }
    if (autoStartHandled.current) return;
    autoStartHandled.current = true;
    locateUser();
  }, [startNearMe]);

  return <section aria-label="Mapa de anunciantes" className="mb-8 rounded-2xl border border-stone-200 bg-white p-3 sm:p-5">
    <div className="grid grid-cols-1 items-start gap-y-2 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] lg:gap-5">
    <aside className="min-w-0 lg:col-start-2 lg:row-start-1 lg:sticky lg:top-4">
      <div className="relative isolate overflow-hidden rounded-xl border border-stone-200">
        <div ref={host} id="advertiser-map" aria-label="Mapa interativo dos anunciantes" className="h-[360px] w-full bg-stone-100 sm:h-[440px]" />
        <div className="absolute bottom-12 left-3 z-20 flex max-w-[calc(100%-24px)] flex-wrap gap-2">
          <button type="button" id="near-me" disabled={locating} onClick={() => { onNearMe(); locateUser(); }} className="flex min-h-10 items-center justify-center gap-2 rounded-lg bg-stone-900/95 px-3 py-2 text-xs font-semibold text-white shadow-lg backdrop-blur disabled:opacity-60"><LocateFixed size={15} />{locating ? 'Localizando…' : position ? 'Atualizar localização' : 'Perto de mim'}{!locating && !position && <span className="gca-new-label">Novo</span>}</button>
          <button type="button" id="adjust-location" onClick={() => setAdjustingLocation(value => !value)} className="flex min-h-10 items-center justify-center gap-2 rounded-lg border border-stone-300 bg-white/95 px-3 py-2 text-xs font-semibold text-stone-700 shadow-lg backdrop-blur hover:border-amber-400 hover:text-amber-900"><MapPin size={15} aria-hidden="true" />{adjustingLocation ? 'Cancelar escolha' : position ? 'Ajustar no mapa' : 'Escolher no mapa'}</button>
        </div>
        <div aria-label="Controles de zoom do mapa" className="absolute left-3 top-3 z-10 flex flex-col overflow-hidden rounded-xl border border-stone-200 bg-white shadow-lg">
          <button type="button" aria-label="Aumentar zoom" title="Aumentar zoom" onClick={() => { const currentMap = map.current; if (currentMap) currentMap.setZoom(Math.min(20, (currentMap.getZoom() ?? 15) + 1)); }} className="grid size-11 place-items-center text-stone-800 transition hover:bg-stone-100 active:bg-stone-200"><Plus size={20} /></button>
          <div className="h-px bg-stone-200" />
          <button type="button" aria-label="Diminuir zoom" title="Diminuir zoom" onClick={() => { const currentMap = map.current; if (currentMap) currentMap.setZoom(Math.max(12, (currentMap.getZoom() ?? 15) - 1)); }} className="grid size-11 place-items-center text-stone-800 transition hover:bg-stone-100 active:bg-stone-200"><Minus size={20} /></button>
        </div>
      </div>
    <p role="status" className="mt-3 text-sm font-medium text-stone-700">{position ? `${nearby.length} anunciantes em até ${radiusKm} km` : `${mapped.length} de ${businesses.length} anunciantes localizados`}{loading ? ' · Carregando endereços…' : ''}{unresolved > 0 && ` · ${unresolved} sem posição confirmada; consulte na lista.`}</p>
      <p className="mt-2 text-sm leading-relaxed text-stone-600">Localização opcional. Os círculos contam anunciantes por área; aproxime para separar os pontos. Dourado indica anunciantes pagos.</p>
    </aside>
    <div className="min-w-0 lg:col-start-1 lg:row-start-1">
    <div className="min-w-0">
    <div className="mb-1 sm:mb-3">
      <div><h3 className="font-bold text-stone-900">Explore os anunciantes no mapa</h3><p className="mt-1 hidden text-xs text-stone-500 sm:block">{position ? 'Mais próximos primeiro · distâncias aproximadas em linha reta.' : 'Encontre comércios em Araraquara ou veja os mais próximos de você.'}</p></div>
    </div>
    {locationError && <p role="status" className="mb-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{locationError}</p>}
    {position && <div className="mb-3 flex flex-wrap items-center gap-3 text-xs text-stone-600">
      <span>{locationSource === 'manual' ? 'Ponto escolhido manualmente no mapa.' : <>Precisão informada pelo aparelho: cerca de {formatDistance(accuracy / 1000)}.{accuracy > 1000 && <span className="ml-1 text-amber-800">Pode estar aproximada; ajuste no mapa para maior precisão.</span>}</>}</span>
      <label htmlFor="nearby-radius" className="flex min-h-10 items-center gap-2 font-semibold">Raio de busca
        <select id="nearby-radius" aria-label="Raio de busca" value={radiusKm} onChange={event => { setRadiusKm(Number(event.target.value)); setLimit(20); }} className="min-h-10 rounded-lg border border-stone-300 bg-white px-2 text-stone-800">
          {[3, 5, 10, 25, 50].map(radius => <option key={radius} value={radius}>{radius} km</option>)}
        </select>
      </label>
      <button type="button" onClick={() => { setPosition(null); setLocationError(''); setAdjustingLocation(false); }} className="min-h-9 underline">Remover minha localização</button>
    </div>}
    {adjustingLocation && <p role="status" className="mb-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">Clique no ponto correto do mapa para refinar sua busca.</p>}
    {error && <div role="alert" className="mb-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{error} <button type="button" onClick={() => { setReady(false); setRetry(v => v + 1); }} className="min-h-9 font-bold underline">Tentar novamente</button></div>}
    {!loading && !visibleBusinesses.length && !error && <p className="py-4 text-sm text-stone-600">{position ? `Nenhum anunciante encontrado em até ${radiusKm} km. Aumente o raio ou escolha um ponto no mapa.` : 'Nenhum endereço confirmado para estes filtros. Tente outra pesquisa ou volte à lista.'}</p>}
    </div>
    <div className="min-w-0 mt-2">
    <ol aria-label={position ? 'Anunciantes por proximidade' : 'Anunciantes no mapa'} className="grid grid-cols-1 gap-3">
      {visibleBusinesses.slice(0, limit).map(({ business: b, point, distance }) => <li key={b.id} data-map-business={b.id} data-distance={distance ?? undefined} className={`rounded-xl border p-3 ${selected === b.id ? 'border-amber-500 bg-amber-50' : 'border-stone-200'}`}>
        <div className="flex items-start justify-between gap-2"><button type="button" onClick={() => { setSelected(b.id); map.current?.panTo(point); map.current?.setZoom(17); host.current?.scrollIntoView({ block: 'center', behavior: 'smooth' }); }} className="min-h-9 text-left font-bold text-stone-900">{b.name}</button>{b.planType === 'paid' && <span className="flex shrink-0 items-center gap-1 text-xs text-amber-700"><Star size={13} />Destaque</span>}</div>
        <p className="mt-1 flex gap-1 text-xs text-stone-600"><MapPin size={14} className="shrink-0" />{b.address} · {b.neighborhood}</p>
        {distance !== null && <p className="mt-2 text-sm font-semibold text-stone-800">Aproximadamente {formatDistance(distance)}</p>}
        {point.approximate && <p className="mt-1 text-xs text-stone-500">Posição aproximada pelo endereço.</p>}
        <div className="mt-2 flex flex-wrap gap-3 text-xs font-semibold"><a href={businessViewUrl(b)} onClick={e => { if (!hasBusinessPage(b)) { e.preventDefault(); onOpenDetails(b); } }} className="flex min-h-11 items-center text-amber-800">Ver anunciante</a><a href={`https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent([b.street, b.number, b.neighborhood, b.city || 'Araraquara', b.state || 'SP'].filter(Boolean).join(', '))}`} target="_blank" rel="noopener noreferrer" className="flex min-h-11 items-center gap-1 text-stone-700"><Navigation size={14} />Como chegar</a></div>
      </li>)}
    </ol>
    {visibleBusinesses.length > limit && <button type="button" onClick={() => setLimit(v => v + 20)} className="mt-4 min-h-11 w-full rounded-xl border border-stone-200 text-sm font-semibold">Mostrar mais anunciantes</button>}
    </div>
    </div>
    </div>
  </section>;
}
