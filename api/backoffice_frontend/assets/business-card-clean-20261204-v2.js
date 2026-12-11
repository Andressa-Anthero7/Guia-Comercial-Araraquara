(() => {
  const CARD_SELECTOR = '[id^="business-card-"]';
  const PANEL_SELECTOR = '[aria-label^="Compartilhar "], [aria-label^="Contato e compartilhamento "]';

  function addInlineNewLabel(card, body) {
    const heading = body.querySelector('h3');
    if (!heading) return;
    heading.classList.add('gca-card-heading-v1');
    const separateLabel = [...body.children].find(node => node !== heading && /anunciante\s+novo/i.test(node.innerText || ''));
    if (separateLabel) separateLabel.classList.add('gca-card-new-separate-v1');
    const alreadyInline = [...heading.children].some(node => /novo\s+anunciante/i.test(node.innerText || ''));
    if (!alreadyInline && separateLabel) {
      const anchor = heading.querySelector('a');
      if (!anchor) return;
      const label = document.createElement('span');
      label.className = 'gca-card-inline-new-v1';
      label.textContent = 'Novo anunciante';
      anchor.insertAdjacentElement('afterend', label);
    }
    heading.style.setProperty('grid-column', '1 / -1', 'important');
    heading.style.setProperty('grid-row', '2', 'important');
  }

  function getContactLink(card, panel) {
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

  function removeUnsupportedActions(panel) {
    for (const control of panel.querySelectorAll('a, button')) {
      const label = `${control.getAttribute('aria-label') || ''} ${control.title || ''} ${control.innerText || ''} ${control.getAttribute('href') || ''}`;
      if (/instagram|tiktok/i.test(label)) control.remove();
    }
    for (const link of [...panel.querySelectorAll('a[href*="wa.me/"]')]) {
      try {
        if (new URL(link.href).pathname === '/') link.remove();
      } catch {
        link.remove();
      }
    }
  }

  function setGridPosition(element, column, row = 5) {
    if (!element) return;
    element.classList.add('gca-card-icon-row-v1');
    element.style.setProperty('grid-column', String(column), 'important');
    element.style.setProperty('grid-row', String(row), 'important');
  }

  function enhanceCard(card) {
    card.classList.add('gca-card-clean-v1');
    const body = card.querySelector(':scope > div:nth-child(2)');
    if (!body) return;
    body.classList.add('gca-card-body-cta-v1');
    body.style.setProperty('display', 'grid', 'important');
    body.style.setProperty('grid-template-columns', '40px 40px 40px minmax(0, 1fr)', 'important');
    body.style.setProperty('column-gap', '0.25rem', 'important');
    body.style.setProperty('row-gap', '0', 'important');
    body.style.setProperty('align-items', 'center', 'important');

    const ratingRow = body.firstElementChild;
    if (ratingRow) {
      ratingRow.classList.add('gca-card-rating-row-v1');
      ratingRow.style.setProperty('grid-column', '1 / -1', 'important');
      ratingRow.style.setProperty('grid-row', '1', 'important');
    }

    const description = body.querySelector(':scope > p');
    if (description) {
      description.classList.add('gca-card-description-v1');
      description.style.setProperty('grid-column', '1 / -1', 'important');
      description.style.setProperty('grid-row', '3', 'important');
      description.style.setProperty('display', '-webkit-box', 'important');
      description.style.setProperty('-webkit-box-orient', 'vertical', 'important');
      description.style.setProperty('-webkit-line-clamp', '2', 'important');
      description.style.setProperty('max-height', '2.9em', 'important');
      description.style.setProperty('overflow', 'hidden', 'important');
    }

    const tags = [...body.children].find(node => [...node.querySelectorAll('span')].some(span => span.innerText.trim().startsWith('#')));
    if (tags) {
      tags.classList.add('gca-card-tags-v1');
      tags.style.setProperty('display', 'none', 'important');
    }

    const divider = [...body.children].find(node => node !== ratingRow && node.classList.contains('my-3'));
    if (divider) {
      divider.classList.add('gca-card-divider-v1');
      divider.style.setProperty('grid-column', '1 / -1', 'important');
      divider.style.setProperty('grid-row', '4', 'important');
      divider.style.setProperty('margin', '0.75rem 0 0.5rem', 'important');
    }

    addInlineNewLabel(card, body);
    const panel = card.querySelector(PANEL_SELECTOR);
    if (!panel) return;
    panel.classList.add('gca-card-share-actions-v1');
    panel.setAttribute('aria-label', `Contato e compartilhamento de ${card.querySelector('h3')?.innerText.trim() || 'anunciante'}`);
    panel.style.setProperty('display', 'contents', 'important');
    const section = panel.parentElement;
    if (section) {
      section.classList.add('gca-card-share-section-v1');
      section.style.setProperty('display', 'contents', 'important');
      const heading = [...section.children].find(child => child !== panel && /^compartilhar\b/i.test(child.innerText.trim()));
      if (heading) heading.remove();
    }

    removeUnsupportedActions(panel);
    const contactLink = getContactLink(card, panel);
    const primaryActions = contactLink?.parentElement;
    if (primaryActions) {
      primaryActions.classList.add('gca-card-primary-actions-v1');
      primaryActions.style.setProperty('display', 'contents', 'important');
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

    const details = card.querySelector('[id^="business-details-btn-"]');
    if (details) {
      details.classList.add('gca-card-cta-v1');
      const text = details.querySelector('span');
      if (text) text.textContent = 'Ver mais';
      details.setAttribute('aria-label', `Ver mais sobre ${card.querySelector('h3')?.innerText.trim() || 'anunciante'}`);
      details.title = details.getAttribute('aria-label');
      details.style.setProperty('grid-column', '4', 'important');
      details.style.setProperty('grid-row', '5', 'important');
      details.style.setProperty('justify-self', 'end', 'important');
    }

    let column = 1;
    for (const action of panel.querySelectorAll('a[aria-label*="WhatsApp"], a[aria-label*="Facebook"], button[aria-label*="Copiar link"]')) {
      setGridPosition(action, column++);
    }
    for (const status of body.querySelectorAll('[role="status"]')) {
      status.classList.add('gca-card-share-feedback-v1');
      status.style.setProperty('grid-column', '1 / -1', 'important');
      status.style.setProperty('grid-row', '6', 'important');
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
