import type { Business } from '../types';

export type Point = { lat: number; lng: number; approximate?: boolean };

export function distanceKm(a: Point, b: Point) {
  const rad = Math.PI / 180;
  const value = Math.sin((b.lat - a.lat) * rad / 2) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin((b.lng - a.lng) * rad / 2) ** 2;
  return 6371.0088 * 2 * Math.asin(Math.sqrt(Math.min(1, value)));
}

export function formatDistance(km: number) {
  return km < 1 ? `${Math.round(km * 1000)} m` : `${km.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} km`;
}

export function addressKey(b: Business) {
  return JSON.stringify([b.id, b.street, b.number, b.neighborhood, b.city, b.state]);
}

let mapsPromise: Promise<void> | undefined;
export function loadGoogleMaps(key: string) {
  if (window.google?.maps?.Map) return Promise.resolve();
  if (!mapsPromise) mapsPromise = new Promise<void>((resolve, reject) => {
    const callback = '__gcaMapReady';
    const target = window as unknown as Record<string, unknown>;
    const script = document.createElement('script');
    const timer = window.setTimeout(() => fail(), 20000);
    const fail = () => { clearTimeout(timer); delete target[callback]; script.remove(); mapsPromise = undefined; reject(new Error('Não foi possível carregar o Google Maps. Tente novamente.')); };
    target[callback] = () => { clearTimeout(timer); delete target[callback]; resolve(); };
    script.async = true;
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&callback=${callback}&loading=async&language=pt-BR&region=BR`;
    script.onerror = fail;
    document.head.appendChild(script);
  });
  return mapsPromise;
}
