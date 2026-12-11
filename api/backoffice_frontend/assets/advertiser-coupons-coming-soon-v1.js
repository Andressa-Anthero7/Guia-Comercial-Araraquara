(() => {
  const couponPath = "/area-do-anunciante/cupons";
  const cardId = "gca-coupons-coming-soon";
  const publicCouponNav = "#nav-item-cupons, #mobile-nav-item-cupons";
  const normalizePath = () => window.location.pathname.replace(/\/+$/, "");

  function markPublicCouponNav() {
    document.querySelectorAll(publicCouponNav).forEach(button => {
      if (!button.querySelector(".gca-coupons-nav-badge")) {
        const badge = document.createElement("span");
        badge.className = "gca-new-label gca-coupons-nav-badge";
        badge.textContent = "Em breve";
        badge.setAttribute("aria-hidden", "true");
        button.append(badge);
      }
      if (!button.hasAttribute("aria-label")) button.setAttribute("aria-label", "Cupons — Em breve");
    });
  }

  function syncCouponsPage() {
    markPublicCouponNav();
    const content = document.querySelector("#advertiser-content");
    const body = content?.querySelector(":scope > .workspace-body");
    if (!content || !body) return;

    const isCoupons = normalizePath() === couponPath;
    body.hidden = isCoupons;
    let card = content.querySelector(`#${cardId}`);

    if (isCoupons && !card) {
      card = document.createElement("section");
      card.id = cardId;
      card.className = "gca-coupons-coming-soon";
      card.setAttribute("aria-labelledby", "gca-coupons-coming-soon-title");
      card.innerHTML = `
        <div class="gca-coupons-coming-soon-icon" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3 8V6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 8v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-8Z"/><path d="M13 5v2m0 4v2m0 4v2"/></svg>
        </div>
        <div class="gca-coupons-coming-soon-copy">
          <span class="gca-coupons-coming-soon-label">EM BREVE</span>
          <h3 id="gca-coupons-coming-soon-title">Cupons para impulsionar seu negócio</h3>
          <p>Estamos preparando uma nova experiência para criar ofertas e acompanhar os resultados dos seus cupons.</p>
          <p class="gca-coupons-coming-soon-note">Seus cupons e dados atuais permanecem preservados.</p>
        </div>`;
      body.insertAdjacentElement("afterend", card);
    } else if (!isCoupons && card) {
      card.remove();
    }

    const navLink = document.querySelector(`.workspace-sidebar nav a[href="${couponPath}"]`);
    if (navLink && !navLink.querySelector(".gca-coupons-coming-soon-badge")) {
      const badge = document.createElement("span");
      badge.className = "gca-coupons-coming-soon-badge";
      badge.textContent = "Em breve";
      badge.setAttribute("aria-hidden", "true");
      navLink.append(badge);
    }
  }

  const observer = new MutationObserver(syncCouponsPage);
  observer.observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("advertiser-routechange", syncCouponsPage);
  window.addEventListener("popstate", syncCouponsPage);
  syncCouponsPage();
})();
