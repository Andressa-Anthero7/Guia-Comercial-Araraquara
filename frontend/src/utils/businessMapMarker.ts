import type { Business } from '../types';
import type { Point } from './businessMap';

export type MapBusinessPoint = { business: Business; point: Point };
export type MapMarkerPlacement =
  | (MapBusinessPoint & { kind: 'business'; offsetX: number; offsetY: number })
  | { kind: 'cluster'; businesses: MapBusinessPoint[]; point: Point; label: string; paidCount: number; scope: 'region' | 'nearby' };

const imageQueue: Array<() => void> = [];
let activeImageLoads = 0;
const MAX_ACTIVE_IMAGE_LOADS = 24;

function pumpImageQueue() {
  while (activeImageLoads < MAX_ACTIVE_IMAGE_LOADS && imageQueue.length) imageQueue.shift()?.();
}

function loadMarkerImage(image: HTMLImageElement, url: string, onLoad: () => void, onError: () => void) {
  imageQueue.push(() => {
    if (!image.isConnected) { pumpImageQueue(); return; }
    activeImageLoads++;
    let finished = false;
    const timeout = window.setTimeout(() => finish(false), 30000);
    const finish = (success: boolean) => {
      if (finished) return;
      finished = true;
      window.clearTimeout(timeout);
      if (image.isConnected) success ? onLoad() : onError();
      activeImageLoads--;
      pumpImageQueue();
    };
    image.onload = () => finish(true);
    image.onerror = () => finish(false);
    image.src = url;
  });
  pumpImageQueue();
}

/** At city scale, group advertisers by neighborhood; closer in, expand to nearby groups. */
export function layoutMapMarkers(items: MapBusinessPoint[], zoom: number, compact: boolean): MapMarkerPlacement[] {
  const prioritized = [...items].sort((a, b) => Number(b.business.planType === 'paid') - Number(a.business.planType === 'paid') || a.business.name.localeCompare(b.business.name));
  if (zoom <= 11) {
    const regions = new Map<string, MapBusinessPoint[]>();
    for (const item of prioritized) {
      const label = item.business.neighborhood?.trim() || 'Região sem bairro';
      const key = label.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
      const group = regions.get(key) ?? [];
      group.push(item);
      regions.set(key, group);
    }
    return [...regions.values()].flatMap(group => group.length > 4
      ? [makeCluster(group, 'region')]
      : fanBusinessMarkers(group, zoom, compact, 24, compact ? 18 : 22));
  }

  if (zoom < 16) return clusterNearby(prioritized, zoom, compact, zoom <= 12 ? 'region' : 'nearby');

  return fanBusinessMarkers(items, zoom, compact, 36, compact ? 34 : 36);
}

/** Keeps small groups individually clickable, separating only markers that would overlap. */
function fanBusinessMarkers(items: MapBusinessPoint[], zoom: number, compact: boolean, threshold: number, spacing: number): MapMarkerPlacement[] {
  const scale = 256 * 2 ** zoom;
  const groups: Array<{ items: MapBusinessPoint[]; pixels: Array<{ x: number; y: number }>; x: number; y: number }> = [];
  const points = items.map(item => {
    const lat = Math.max(-85.0511, Math.min(85.0511, item.point.lat)) * Math.PI / 180;
    return { item, x: (item.point.lng + 180) / 360 * scale, y: (1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2 * scale };
  });

  for (const entry of points) {
    let closest: typeof groups[number] | undefined;
    let closestDistance = threshold;
    for (const group of groups) {
      const distance = Math.hypot(entry.x - group.x, entry.y - group.y);
      if (distance < closestDistance) { closest = group; closestDistance = distance; }
    }
    if (closest) {
      const count = closest.items.length;
      closest.items.push(entry.item);
      closest.pixels.push({ x: entry.x, y: entry.y });
      closest.x += (entry.x - closest.x) / (count + 1);
      closest.y += (entry.y - closest.y) / (count + 1);
    } else groups.push({ items: [entry.item], pixels: [{ x: entry.x, y: entry.y }], x: entry.x, y: entry.y });
  }

  const placements: MapMarkerPlacement[] = [];
  for (const group of groups) {
    let itemIndex = 1;
    let ring = 1;
    const fanPositions = [{ x: 0, y: 0 }];
    while (itemIndex < group.items.length) {
      const capacity = Math.max(6, Math.floor(2 * Math.PI * ring));
      const radius = spacing * ring;
      for (let slot = 0; slot < capacity && itemIndex < group.items.length; slot++, itemIndex++) {
        const angle = -Math.PI / 2 + 2 * Math.PI * slot / capacity;
        fanPositions.push({ x: Math.cos(angle) * radius, y: Math.sin(angle) * radius });
      }
      ring++;
    }
    group.items.forEach((item, index) => {
      const fan = fanPositions[index];
      const actual = group.pixels[index];
      placements.push({ business: item.business, point: item.point, kind: 'business', offsetX: group.x - actual.x + fan.x, offsetY: group.y - actual.y + fan.y });
    });
  }
  return placements;
}

function makeCluster(items: MapBusinessPoint[], scope: 'region' | 'nearby'): MapMarkerPlacement {
  const neighborhoods = new Map<string, number>();
  for (const item of items) {
    const name = item.business.neighborhood?.trim() ?? '';
    if (name) neighborhoods.set(name, (neighborhoods.get(name) ?? 0) + 1);
  }
  const label = [...neighborhoods.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))[0]?.[0]
    ?? (scope === 'region' ? 'Bairro' : 'Por perto');
  return {
    kind: 'cluster',
    businesses: items,
    point: { lat: items.reduce((sum, item) => sum + item.point.lat, 0) / items.length, lng: items.reduce((sum, item) => sum + item.point.lng, 0) / items.length },
    label,
    paidCount: items.filter(item => item.business.planType === 'paid').length,
    scope,
  };
}

function clusterNearby(items: MapBusinessPoint[], zoom: number, compact: boolean, scope: 'region' | 'nearby'): MapMarkerPlacement[] {
  const scale = 256 * 2 ** zoom;
  const cellSize = Math.max(compact ? 14 : 16, (compact ? 40 : 48) * 0.5 * 2 ** (12 - zoom));
  const points = items.map(item => {
    const lat = Math.max(-85.0511, Math.min(85.0511, item.point.lat)) * Math.PI / 180;
    return { item, x: (item.point.lng + 180) / 360 * scale, y: (1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2 * scale };
  });
  const cells = new Map<string, MapBusinessPoint[]>();
  for (const point of points) {
    const cellX = Math.floor(point.x / cellSize), cellY = Math.floor(point.y / cellSize);
    const key = `${cellX}:${cellY}`;
    const bucket = cells.get(key) ?? [];
    bucket.push(point.item);
    cells.set(key, bucket);
  }
  const placements = [...cells.values()].flatMap(group => group.length > 4
    ? [makeCluster(group, scope)]
    : fanBusinessMarkers(group, zoom, compact, 24, compact ? 18 : 22));
  if (scope === 'region') {
    const largestByRegion = new Map<string, Extract<MapMarkerPlacement, { kind: 'cluster' }>>();
    for (const placement of placements) {
      if (placement.kind !== 'cluster') continue;
      const key = placement.label.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
      const previous = largestByRegion.get(key);
      if (!previous || placement.businesses.length > previous.businesses.length) largestByRegion.set(key, placement);
    }
    for (const placement of placements) {
      if (placement.kind !== 'cluster') continue;
      const key = placement.label.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('pt-BR');
      placement.scope = largestByRegion.get(key) === placement ? 'region' : 'nearby';
    }
  }
  return placements;
}

export function businessMapCluster(map: google.maps.Map, cluster: Extract<MapMarkerPlacement, { kind: 'cluster' }>, onClick: () => void, compact = false, zoom = 12) {
  class AdvertiserCluster extends google.maps.OverlayView {
    private button: HTMLButtonElement | null = null;
    private diameter = compact ? (zoom <= 12 ? 20 : zoom <= 13 ? 18 : 16) : (zoom <= 12 ? 24 : zoom <= 13 ? 20 : 18);

    onAdd() {
      const button = document.createElement('button');
      const paid = cluster.paidCount > 0;
      const count = cluster.businesses.length;
      const paidText = cluster.paidCount ? `, ${cluster.paidCount} anunciante${cluster.paidCount === 1 ? '' : 's'} pago${cluster.paidCount === 1 ? '' : 's'}` : '';
      button.type = 'button';
      button.title = `${cluster.label}: ${count} anunciantes${paidText}`;
      button.setAttribute('aria-label', `${cluster.label}, ${count} anunciantes${paidText}. Aproximar o mapa.`);
      button.style.cssText = 'position:absolute;display:flex;flex-direction:column;align-items:center;gap:1px;padding:0;border:0;background:transparent;cursor:pointer;font-family:inherit;transform:translateX(-50%);z-index:' + (paid ? '5' : '2') + ';transition:scale 140ms ease;';

      const circle = document.createElement('span');
      circle.style.cssText = `position:relative;width:${this.diameter}px;height:${this.diameter}px;display:flex;align-items:center;justify-content:center;border:${paid ? '2px solid #fff7ed' : '1.5px solid #fff'};border-radius:50%;background:${paid ? 'rgba(217,119,6,.9)' : 'rgba(51,65,85,.86)'};color:#fff;box-shadow:${paid ? '0 0 0 1.5px #f59e0b88,0 2px 5px #0f172a55' : '0 1px 4px #0f172a44'};`;
      const countNode = document.createElement('strong');
      countNode.textContent = String(count);
      countNode.style.cssText = `font-size:${count > 99 ? 9 : 11}px;line-height:1;font-weight:800;text-shadow:0 1px 2px #0005;`;
      circle.append(countNode);

      const label = document.createElement('span');
      label.textContent = cluster.label;
      label.style.cssText = `display:${cluster.scope === 'region' ? 'block' : 'none'};max-width:${compact ? 72 : 88}px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;padding:0 2px;border:0;border-radius:0;background:transparent;color:#292524;box-shadow:none;font-size:${compact ? 7 : 8}px;font-weight:700;letter-spacing:0;text-transform:none;text-shadow:-1px -1px 0 #fff,1px -1px 0 #fff,-1px 1px 0 #fff,1px 1px 0 #fff,0 1px 3px #fff;`;
      button.append(circle, label);

      if (cluster.paidCount) {
        const paidBadge = document.createElement('span');
        paidBadge.textContent = '\u2605';
        paidBadge.setAttribute('aria-hidden', 'true');
        const badgeSize = zoom <= 12 ? 10 : 8;
        paidBadge.style.cssText = 'position:absolute;left:calc(50% + ' + (this.diameter / 2 - 5) + 'px);top:-2px;width:' + badgeSize + 'px;height:' + badgeSize + 'px;display:flex;align-items:center;justify-content:center;border:1px solid #fff;border-radius:50%;background:#92400e;color:white;font-size:6px;font-weight:800;box-shadow:0 1px 2px #0f172a44;';
        button.append(paidBadge);
      }

      button.onmouseenter = () => { button.style.scale = '1.04'; };
      button.onmouseleave = () => { button.style.scale = '1'; };
      button.onclick = onClick;
      button.animate([{ opacity: 0.75, scale: '0.86' }, { opacity: 1, scale: '1' }], { duration: 150, easing: 'ease-out' });
      google.maps.OverlayView.preventMapHitsAndGesturesFrom(button);
      this.button = button;
      this.getPanes()?.overlayMouseTarget.append(button);
    }

    draw() {
      if (!this.button) return;
      const pixel = this.getProjection().fromLatLngToDivPixel(new google.maps.LatLng(cluster.point));
      if (!pixel) return;
      this.button.style.left = `${pixel.x}px`;
      this.button.style.top = `${pixel.y - this.diameter / 2}px`;
    }

    onRemove() { this.button?.remove(); this.button = null; }
  }
  const marker = new AdvertiserCluster();
  marker.setMap(map);
  return marker;
}

export function businessMapMarker(map: google.maps.Map, point: Point, business: Business, onClick: () => void, offsetX = 0, offsetY = 0, zoom = 16) {
  class LogoMarker extends google.maps.OverlayView {
    private button: HTMLButtonElement | null = null;
    private stem: HTMLDivElement | null = null;

    onAdd() {
      const paid = business.planType === 'paid';
      const button = document.createElement('button');
      button.type = 'button';
      button.title = paid ? `${business.name} · Anunciante em destaque` : business.name;
      button.setAttribute('aria-label', paid ? `Ver ${business.name} no mapa, anunciante em destaque` : `Ver ${business.name} no mapa`);
      button.dataset.mapMarker = business.id;
      const size = paid ? (zoom <= 12 ? 26 : zoom <= 13 ? 28 : 32) : (zoom <= 12 ? 18 : zoom <= 13 ? 22 : 26);
      button.style.cssText = `position:absolute;width:${size}px;height:${size}px;border:${paid ? '3px solid #d97706' : '2px solid #fff'};border-radius:50%;background:${paid ? '#fff7ed' : '#fff'};box-shadow:${paid ? '0 0 0 2px #fbbf2488,0 3px 9px #0f172a88' : '0 2px 7px #0f172a66'};transform:translate(-50%,-50%);cursor:pointer;padding:2px;display:flex;align-items:center;justify-content:center;z-index:${paid ? 3 : 1};`;
      const paidBadge = paid ? document.createElement('span') : null;
      if (paidBadge) {
        paidBadge.textContent = '★';
        paidBadge.setAttribute('aria-hidden', 'true');
        paidBadge.style.cssText = 'position:absolute;top:-5px;right:-5px;width:15px;height:15px;border:1.5px solid #fff;border-radius:50%;background:#b45309;color:#fff;font-size:9px;line-height:12px;text-align:center;box-shadow:0 1px 3px #0f172a66;pointer-events:none;';
      }
      let logoImage: HTMLImageElement | null = null;
      let logoUrl = '';
      const initials = () => {
        button.replaceChildren();
        button.textContent = business.name.split(/\s+/).slice(0, 2).map(word => word[0]).join('').toUpperCase();
        button.style.color = '#334155';
        button.style.fontSize = '9px';
        button.style.fontWeight = '800';
        if (paidBadge) button.append(paidBadge);
      };
      const logo = business.logoImage || business.image;
      if (logo) {
        initials();
        const image = document.createElement('img');
        image.alt = '';
        image.style.cssText = 'display:none;width:100%;height:100%;object-fit:contain;border-radius:50%;pointer-events:none';
        button.append(image);
        logoImage = image;
        logoUrl = logo;
      } else initials();
      button.onclick = onClick;
      button.animate([{ opacity: 0.75, transform: 'translate(-50%,-50%) scale(.86)' }, { opacity: 1, transform: 'translate(-50%,-50%) scale(1)' }], { duration: 150, easing: 'ease-out' });
      google.maps.OverlayView.preventMapHitsAndGesturesFrom(button);
      this.button = button;

      const stem = document.createElement('div');
      stem.style.cssText = 'position:absolute;height:1px;background:#64748b;opacity:.2;transform-origin:0 50%;pointer-events:none;z-index:0;';
      this.stem = stem;
      const panes = this.getPanes()?.overlayMouseTarget;
      panes?.append(stem, button);
      if (logoImage && logoUrl) loadMarkerImage(logoImage, logoUrl, () => {
        logoImage!.style.display = 'block';
        button.replaceChildren(logoImage!);
        if (paidBadge) button.append(paidBadge);
      }, initials);
    }

    draw() {
      const pixel = this.getProjection().fromLatLngToDivPixel(new google.maps.LatLng(point));
      if (!pixel || !this.button) return;
      const x = pixel.x + offsetX;
      const y = pixel.y + offsetY;
      this.button.style.left = `${x}px`;
      this.button.style.top = `${y}px`;
      const length = Math.hypot(offsetX, offsetY);
      if (this.stem) {
        this.stem.style.left = `${pixel.x}px`;
        this.stem.style.top = `${pixel.y}px`;
        this.stem.style.width = `${length}px`;
        this.stem.style.transform = `rotate(${Math.atan2(offsetY, offsetX)}rad)`;
        this.stem.style.display = length > 12 ? 'block' : 'none';
      }
    }

    onRemove() { this.button?.remove(); this.stem?.remove(); this.button = null; this.stem = null; }
  }
  const marker = new LogoMarker();
  marker.setMap(map);
  return marker;
}
