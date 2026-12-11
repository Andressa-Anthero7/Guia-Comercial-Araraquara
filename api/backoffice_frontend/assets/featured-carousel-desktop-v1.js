(() => {
  const desktop = window.matchMedia("(min-width: 1024px)");
  const guidanceText = "Arraste para o lado e conhe\u00e7a nossos destaques; arraste para baixo e veja mais anunciantes.";

  function start() {
    const root = document.getElementById("comercios");
    if (!root) return false;

    function correctStickyGuidance() {
      document.querySelectorAll(".fixed p").forEach((paragraph) => {
        if (paragraph.textContent?.startsWith("Arraste para o lado")) {
          paragraph.dataset.gcaStickyGuidance = "true";
          if (paragraph.textContent !== guidanceText) paragraph.textContent = guidanceText;
        }
      });
    }

    function ensureDesktopScrollGuidance() {
      if (!desktop.matches) return;
      const bar = document.querySelector(".fixed.inset-x-0.bottom-0");
      const search = bar?.querySelector('input[aria-label="Pesquisar anunciantes"]');
      const fields = search?.closest("div.grid");
      if (!bar || !fields || bar.querySelector("[data-gca-desktop-scroll-guidance]")) return;

      const hint = document.createElement("div");
      hint.className = "gca-desktop-scroll-guidance";
      hint.dataset.gcaDesktopScrollGuidance = "true";
      const text = document.createElement("span");
      text.textContent = "Role a página para baixo e veja mais anunciantes.";
      const button = document.createElement("button");
      button.type = "button";
      button.className = "gca-desktop-scroll-arrow";
      button.setAttribute("aria-label", "Ver os demais anunciantes");
      button.title = "Ver os demais anunciantes";
      const arrow = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      arrow.setAttribute("width", "16");
      arrow.setAttribute("height", "16");
      arrow.setAttribute("viewBox", "0 0 24 24");
      arrow.setAttribute("fill", "none");
      arrow.setAttribute("stroke", "currentColor");
      arrow.setAttribute("stroke-width", "2");
      arrow.setAttribute("stroke-linecap", "round");
      arrow.setAttribute("stroke-linejoin", "round");
      arrow.setAttribute("aria-hidden", "true");
      const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
      path.setAttribute("d", "M12 5v14m7-7-7 7-7-7");
      arrow.append(path);
      button.append(arrow);
      button.addEventListener("click", () => {
        const heading = document.getElementById("regular-advertisers-title");
        const root = document.getElementById("comercios");
        const featuredBlock = root && [...root.children].find((child) => child.querySelector("[data-featured-carousel]"));
        const target = heading?.parentElement ?? featuredBlock?.nextElementSibling;
        if (target instanceof HTMLElement) target.scrollIntoView({ behavior: "smooth", block: "start" });
        else window.scrollBy({ top: Math.round(window.innerHeight * 0.8), behavior: "smooth" });
      });
      hint.append(text, button);
      bar.insertBefore(hint, fields);
    }

    function restoreDesktopHeading() {
      const controls = root.querySelector('[role="group"][aria-label="Visualizacao dos anunciantes"]');
      controls?.querySelector("[data-gca-featured-desktop-title]")?.remove();
      controls?.querySelector("[data-gca-featured-desktop-hint]")?.remove();
      root.querySelectorAll("[data-gca-featured-header-source]").forEach((source) => {
        source.style.display = "";
        source.removeAttribute("aria-hidden");
        delete source.dataset.gcaFeaturedHeaderSource;
      });
    }

    function arrangeDesktopHeading() {
      const controls = root.querySelector('[role="group"][aria-label="Visualizacao dos anunciantes"]');
      const carousel = root.querySelector("[data-featured-carousel]");
      if (!controls) return;
      if (!carousel) {
        restoreDesktopHeading();
        return;
      }

      if (controls.querySelector(".gca-featured-title-row")) return;
      const actions = controls.querySelector(":scope > div");
      const featureBlock = [...root.children].find((child) => child.contains(carousel));
      if (!actions || !featureBlock) return;
      const source = [...featureBlock.children].find((child) => child.tagName === "DIV" && child.querySelector("h3:not(.hidden)"));
      const heading = source?.querySelector("h3:not(.hidden)");
      if (!source || !heading) return;

      const titleRow = document.createElement("div");
      titleRow.className = "gca-featured-title-row";
      titleRow.dataset.gcaFeaturedDesktopTitle = "true";

      const icon = source.querySelector("svg")?.cloneNode(true);
      if (icon) {
        icon.setAttribute("aria-hidden", "true");
        icon.setAttribute("class", "");
        titleRow.append(icon);
      }

      const title = heading.cloneNode(true);
      title.className = "";
      titleRow.append(title);

      controls.insertBefore(titleRow, actions);
      source.dataset.gcaFeaturedHeaderSource = "true";
      source.setAttribute("aria-hidden", "true");
      source.style.display = "none";
    }

    function updateLayout() {
      correctStickyGuidance();
      ensureDesktopScrollGuidance();
      if (desktop.matches) arrangeDesktopHeading();
      else restoreDesktopHeading();
    }

    updateLayout();
    desktop.addEventListener("change", updateLayout);
    new MutationObserver(updateLayout).observe(root, { childList: true, subtree: true });
    const appRoot = document.getElementById("root");
    if (appRoot) new MutationObserver(ensureDesktopScrollGuidance).observe(appRoot, { childList: true, subtree: true });
    return true;
  }

  if (start()) return;
  const mount = document.getElementById("root") || document.body;
  const bootstrapObserver = new MutationObserver(() => {
    if (start()) bootstrapObserver.disconnect();
  });
  bootstrapObserver.observe(mount, { childList: true, subtree: true });
})();
