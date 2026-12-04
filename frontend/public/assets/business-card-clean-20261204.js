(() => {
  const CARD_SELECTOR = '[id^="business-card-"]';
  const PANEL_SELECTOR = '[aria-label^="Compartilhar "], [aria-label^="Contato e compartilhamento "]';

  function addInlineNewLabel(card) {
    const body = card.querySelector(':scope > div:nth-child(2)');
    const heading = body?.querySelector('h3');
    if (!body || !heading) return;
    heading.classList.add('gca-card-heading-v1');

    const separateLabel = [...body.children].find(node => node !== heading && /anunciante\s+novo/i.test(node.innerText || ''));
    if (separateLabel) separateLabel.classList.add('gca-card-new-separate-v1');

    const hasInlineLabel = [...heading.children].some(node => /novo\s+anunciante/i.test(node.innerText || ''));
    if (!hasInlineLabel && separateLabel) {
      const anchor = heading.querySelector('a');
      if (!anchor) return;
      const label = document.createElement('span');
      label.className = 'gca-card-inline-new-v1';
      label.textContent = 'Novo anunciante';
      anchor.insertAdjacentElement('afterend', label);
    }
  }

  function getContactLink(card) {
    const direct = card.querySelector('a[id^="business-whatsapp-"]');
    if (direct) return direct;
    return [...card.querySelectorAll('a[href*="wa.me/"]')].find(link => {
      try {
        const path = new URL(link.href).pathname;
        return path.length > 1 && !link.closest(PANEL_SELECTOR);
      } catch {
        return false;
      }
    }) || null;
  }

  function removeUnsupportedSocials(panel) {
    for (const control of panel.querySelectorAll('a, button')) {
      const label = `${control.getAttribute('aria-label') || ''} ${control.title || ''} ${control.innerText || ''} ${control.getAttribute('href') || ''}`;
      if (/instagram|tiktok/i.test(label)) control.remove();
    }
  }

  function enhanceCard(card) {
    card.classList.add('gca-card-clean-v1');
    const body = card.querySelector(':scope > div:nth-child(2)');
    const description = body?.querySelector(':scope > p');
    if (description) {
      description.style.setProperty('display', '-webkit-box', 'important');
      description.style.setProperty('-webkit-box-orient', 'vertical', 'important');
      description.style.setProperty('-webkit-line-clamp', '2', 'important');
      description.style.setProperty('max-height', '2.9em', 'important');
      description.style.setProperty('overflow', 'hidden', 'important');
    }
    addInlineNewLabel(card);

    const panel = card.querySelector(PANEL_SELECTOR);
    if (!panel) return;
    panel.classList.add('gca-card-share-actions-v1');
    panel.setAttribute('aria-label', `Contato e compartilhamento de ${card.querySelector('h3')?.innerText.trim() || 'anunciante'}`);
    const section = panel.parentElement;
    if (section) {
      section.classList.add('gca-card-share-section-v1');
      const heading = [...section.children].find(child => child !== panel && /^compartilhar\b/i.test(child.innerText.trim()));
      if (heading) heading.remove();
    }

    removeUnsupportedSocials(panel);
    for (const link of [...panel.querySelectorAll('a[href*="wa.me/"]')]) {
      try {
        if (new URL(link.href).pathname === '/') link.remove();
      } catch {
        link.remove();
      }
    }

    const contactLink = getContactLink(card);
    const primaryActions = contactLink?.parentElement;
    if (primaryActions) {
      primaryActions.classList.add('gca-card-primary-actions-v1');
      contactLink.classList.add('gca-card-contact-hidden-v1');
    }

    if (contactLink && !panel.querySelector('.gca-card-contact-icon-v1')) {
      const icon = contactLink.querySelector('img');
      if (icon) {
        const action = document.createElement('a');
        action.className = 'gca-card-action-icon-v1 gca-card-contact-icon-v1';
        action.href = contactLink.href;
        action.target = '_blank';
        action.rel = 'noopener noreferrer';
        action.title = `Conversar com ${card.querySelector('h3')?.innerText.trim() || 'anunciante'} no WhatsApp`;
        action.setAttribute('aria-label', action.title);
        action.append(icon.cloneNode(true));
        panel.insertBefore(action, panel.firstChild);
      }
    }
  }

  function enhanceAll() {
    document.querySelectorAll(CARD_SELECTOR).forEach(enhanceCard);
  }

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
