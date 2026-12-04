(() => {
  const CARD_SELECTOR = '[id^="business-card-"]';
  const PANEL_SELECTOR = '[aria-label^="Compartilhar "]';

  function getProfileUrl(card) {
    const profileLink = card.querySelector('h3 a[href]');
    if (profileLink) return profileLink.href;

    const facebookLink = card.querySelector('a[href*="facebook.com/sharer"]');
    if (facebookLink) {
      try {
        return new URL(facebookLink.href).searchParams.get('u') || location.href;
      } catch {
        return location.href;
      }
    }
    return location.href;
  }

  function enhanceCard(card) {
    card.classList.add('gca-card-clean-v1');
    const description = card.querySelector(':scope > div:nth-child(2) > p');
    if (description) {
      description.style.setProperty('display', '-webkit-box', 'important');
      description.style.setProperty('-webkit-box-orient', 'vertical', 'important');
      description.style.setProperty('-webkit-line-clamp', '2', 'important');
      description.style.setProperty('max-height', '2.9em', 'important');
      description.style.setProperty('overflow', 'hidden', 'important');
    }
    const panel = card.querySelector(PANEL_SELECTOR);
    if (!panel) return;

    panel.classList.add('gca-card-share-actions-v1');
    const section = panel.parentElement;
    if (section) {
      section.classList.add('gca-card-share-section-v1');
      const heading = [...section.children].find(child => child !== panel && /^compartilhar\b/i.test(child.innerText.trim()));
      if (heading) heading.remove();
    }

    const profileUrl = getProfileUrl(card);
    for (const control of panel.querySelectorAll('a, button')) {
      const label = `${control.getAttribute('aria-label') || ''} ${control.title || ''} ${control.innerText || ''}`;
      const network = /instagram/i.test(label) ? 'Instagram' : /tiktok/i.test(label) ? 'TikTok' : '';
      if (!network) continue;
      control.setAttribute('aria-label', `Compartilhar ${card.querySelector('h3')?.innerText.trim() || 'perfil'} pelo ${network}`);
      control.title = `Compartilhar pelo ${network} ou copiar o link`;
      if (control instanceof HTMLAnchorElement) control.href = profileUrl;
    }
  }

  function enhanceAll() {
    document.querySelectorAll(CARD_SELECTOR).forEach(enhanceCard);
  }

  async function shareOrCopy(card, network) {
    const url = getProfileUrl(card);
    const name = card.querySelector('h3')?.innerText.trim() || 'este anunciante';
    const title = `Confira ${name} no Guia Comercial Araraquara`;
    if (typeof navigator.share === 'function') {
      try {
        await navigator.share({ title: name, text: title, url });
        return;
      } catch (error) {
        if (error?.name === 'AbortError') return;
      }
    }

    let message = `Link copiado. Cole no ${network}.`;
    try {
      await navigator.clipboard.writeText(url);
    } catch {
      window.prompt(`Copie o link e cole no ${network}:`, url);
      message = `Copie o link para compartilhar no ${network}.`;
    }

    const panel = card.querySelector(PANEL_SELECTOR);
    if (!panel) return;
    let status = card.querySelector('.gca-card-share-feedback-v1');
    if (!status) {
      status = document.createElement('p');
      status.className = 'gca-card-share-feedback-v1';
      status.setAttribute('role', 'status');
      panel.insertAdjacentElement('afterend', status);
    }
    status.textContent = message;
    window.clearTimeout(Number(status.dataset.clearTimer));
    status.dataset.clearTimer = String(window.setTimeout(() => { status.textContent = ''; }, 4000));
  }

  document.addEventListener('click', event => {
    if (!(event.target instanceof Element)) return;
    const control = event.target.closest(`${CARD_SELECTOR} a, ${CARD_SELECTOR} button`);
    if (!control) return;
    const label = `${control.getAttribute('aria-label') || ''} ${control.title || ''} ${control.innerText || ''}`;
    const network = /instagram/i.test(label) ? 'Instagram' : /tiktok/i.test(label) ? 'TikTok' : '';
    if (!network || !control.closest(PANEL_SELECTOR)) return;

    event.preventDefault();
    event.stopImmediatePropagation();
    void shareOrCopy(control.closest(CARD_SELECTOR), network);
  }, true);

  enhanceAll();
  new MutationObserver(records => {
    for (const record of records) {
      for (const node of record.addedNodes) {
        if (!(node instanceof Element)) continue;
        const enclosingCard = node.matches(CARD_SELECTOR) ? node : node.closest(CARD_SELECTOR);
        if (enclosingCard) enhanceCard(enclosingCard);
        node.querySelectorAll(CARD_SELECTOR).forEach(enhanceCard);
      }
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
