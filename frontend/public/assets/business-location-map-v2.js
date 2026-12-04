(() => {
  const selector = "iframe[id='landing-maps-embed'], iframe[id='modal-maps-embed']";
  const attemptedFrames = new WeakSet();
  const activeMaps = new Map();
  let mapsPromise;

  function addressLines(section) {
    const address = section?.querySelector("address");
    return [...(address?.querySelectorAll("span span") ?? [])]
      .map((line) => line.textContent.trim())
      .filter(Boolean);
  }

  function mapQuery(lines) {
    return [...lines, "Brasil"].join(", ");
  }

  function updateDirectionsLink(section, query) {
    const link = section?.querySelector("a[id$='-maps-redirect']");
    if (!link) return;
    const url = new URL("https://www.google.com/maps/search/");
    url.searchParams.set("api", "1");
    url.searchParams.set("query", query);
    if (link.href !== url.href) link.href = url.href;
  }

  function loadGoogleMaps(key) {
    if (window.google?.maps?.Map) return Promise.resolve();
    if (!mapsPromise) {
      mapsPromise = new Promise((resolve, reject) => {
        const callback = "__gcaBusinessLocationMapReady";
        const target = window;
        const script = document.createElement("script");
        const timeout = window.setTimeout(fail, 20000);
        function fail() {
          window.clearTimeout(timeout);
          delete target[callback];
          script.remove();
          mapsPromise = undefined;
          reject(new Error("Google Maps indisponível"));
        }
        target[callback] = () => {
          window.clearTimeout(timeout);
          delete target[callback];
          resolve();
        };
        script.async = true;
        script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(key)}&callback=${callback}&loading=async&language=pt-BR&region=BR`;
        script.onerror = fail;
        document.head.append(script);
      });
    }
    return mapsPromise;
  }

  function findBusiness(items, frame) {
    const id = frame.dataset.businessId;
    if (id) return items.find((item) => String(item.id) === id);

    const hostname = window.location.hostname.toLowerCase();
    const suffix = ".guiacomararaquara.com.br";
    const tenant = hostname.endsWith(suffix) ? hostname.slice(0, -suffix.length) : "";
    const preview = new URLSearchParams(window.location.search).get("subdomain")?.toLowerCase() ?? "";
    const subdomain = tenant || preview;
    return subdomain ? items.find((item) => item.public_subdomain?.toLowerCase() === subdomain) : undefined;
  }

  function addAdvertiserMarker(map, point, business, address) {
    const popup = new google.maps.InfoWindow();
    class AdvertiserLocationMarker extends google.maps.OverlayView {
      button = null;

      onAdd() {
        const paid = business.plan_type === "paid";
        const button = document.createElement("button");
        button.type = "button";
        button.dataset.businessLocationMarker = String(business.id);
        button.title = business.name;
        button.setAttribute("aria-label", `Localização de ${business.name}`);
        button.style.cssText = `position:absolute;width:46px;height:46px;display:flex;align-items:center;justify-content:center;padding:3px;border:${paid ? "3px solid #d97706" : "2px solid #fff"};border-radius:50%;background:#fff;box-shadow:${paid ? "0 0 0 2px #fbbf2488,0 3px 9px #0f172a88" : "0 2px 7px #0f172a66"};transform:translate(-50%,-50%);cursor:pointer;z-index:4;`;

        const imageUrl = business.logo_image || business.image_url || "";
        const showInitials = () => {
          button.replaceChildren();
          button.textContent = business.name.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase();
          button.style.color = "#334155";
          button.style.fontSize = "12px";
          button.style.fontWeight = "800";
        };
        if (imageUrl) {
          const image = document.createElement("img");
          image.alt = "";
          image.loading = "lazy";
          image.style.cssText = "width:100%;height:100%;object-fit:contain;border-radius:50%;pointer-events:none";
          image.onerror = showInitials;
          image.src = imageUrl;
          button.append(image);
        } else showInitials();

        button.addEventListener("click", () => {
          const content = document.createElement("div");
          const name = document.createElement("strong");
          name.textContent = business.name;
          const line = document.createElement("p");
          line.textContent = address.join(", ");
          content.append(name, line);
          popup.setContent(content);
          popup.setPosition(point);
          popup.open({ map });
        });
        google.maps.OverlayView.preventMapHitsAndGesturesFrom(button);
        this.button = button;
        this.getPanes()?.overlayMouseTarget.append(button);
      }

      draw() {
        const pixel = this.getProjection().fromLatLngToDivPixel(new google.maps.LatLng(point));
        if (pixel && this.button) {
          this.button.style.left = `${pixel.x}px`;
          this.button.style.top = `${pixel.y}px`;
        }
      }

      onRemove() {
        this.button?.remove();
        this.button = null;
      }
    }

    const marker = new AdvertiserLocationMarker();
    marker.setMap(map);
    return marker;
  }

  async function enhanceMap(frame) {
    if (attemptedFrames.has(frame)) return;
    attemptedFrames.add(frame);

    const section = frame.closest("section");
    const lines = addressLines(section);
    if (!lines.length) return;
    const query = mapQuery(lines);
    updateDirectionsLink(section, query);

    let host;
    try {
      const businessesResponse = await fetch("/api/businesses/", { credentials: "same-origin" });
      if (!businessesResponse.ok) return;
      const businesses = await businessesResponse.json();
      if (!Array.isArray(businesses)) return;
      const business = findBusiness(businesses, frame);
      if (!business) return;

      const [configResponse, locationsResponse] = await Promise.all([
        fetch("/api/map/config/", { credentials: "same-origin" }),
        fetch(`/api/map/locations/?ids=${encodeURIComponent(business.id)}`, { credentials: "same-origin" }),
      ]);
      if (!configResponse.ok || !locationsResponse.ok) return;
      const config = await configResponse.json();
      const locations = await locationsResponse.json();
      const point = locations.locations?.[String(business.id)];
      if (!config.key || !point || !Number.isFinite(point.lat) || !Number.isFinite(point.lng)) return;

      await loadGoogleMaps(config.key);
      if (!frame.isConnected) return;

      const parent = frame.parentElement;
      if (!parent) return;
      host = document.createElement("div");
      host.id = frame.id;
      host.className = frame.className;
      host.setAttribute("role", "region");
      host.setAttribute("aria-label", `Mapa de ${business.name} com marcador do anunciante`);
      host.style.width = "100%";
      host.style.height = "100%";
      frame.replaceWith(host);

      const map = new google.maps.Map(host, {
        center: point,
        zoom: 15,
        minZoom: 12,
        maxZoom: 20,
        mapTypeControl: false,
        streetViewControl: false,
        clickableIcons: false,
        gestureHandling: "cooperative",
        ...(config.mapId ? { mapId: config.mapId } : {}),
      });
      const marker = addAdvertiserMarker(map, point, business, lines);
      activeMaps.set(host, { map, marker });
    } catch {
      if (host?.isConnected) host.replaceWith(frame);
    }
  }

  function scanMaps() {
    document.querySelectorAll(selector).forEach((frame) => { void enhanceMap(frame); });
    for (const [host, active] of activeMaps) {
      if (host.isConnected) continue;
      active.marker.setMap(null);
      google.maps.event.clearInstanceListeners(active.map);
      activeMaps.delete(host);
    }
  }

  scanMaps();
  new MutationObserver(scanMaps).observe(document.documentElement, { childList: true, subtree: true });
})();
