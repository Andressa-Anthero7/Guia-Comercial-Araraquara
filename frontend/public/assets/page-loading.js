(() => {
  const overlay = document.getElementById('gca-page-loading');
  const root = document.getElementById('root');
  if (!overlay || !root) return;
  document.documentElement.classList.add('gca-page-loading-active');
  root.setAttribute('aria-busy', 'true');
  root.inert = true;
  let finishing = false;
  const observer = new MutationObserver(check);
  const watchdog = setTimeout(() => {
    observer.disconnect();
    if (root.querySelector('[data-gca-server-content]')) {
      root.removeAttribute('aria-busy');
      root.inert = false;
      overlay.remove();
      document.documentElement.classList.remove('gca-page-loading-active');
      return;
    }
    // A stalled request or bundle must leave an actionable recovery screen.
    overlay.querySelector('p').textContent = 'O carregamento está demorando. Tente novamente.';
    const button = document.createElement('button');
    button.textContent = 'Recarregar página';
    button.onclick = () => window.location.reload();
    overlay.querySelector('.gca-loading-card').appendChild(button);
  }, 30000);

  function check() {
    if (finishing || !root.children.length) return;
    if (root.querySelector('[data-gca-server-content]')) return;
    const directoryShellReady = root.querySelector('header') && root.querySelector('#comercios');
    const statuses = [...root.querySelectorAll('[role="status"]')];
    if (!directoryShellReady && statuses.some(node => /carregando/i.test(node.textContent))) return;
    if (!directoryShellReady && /^carregando/i.test(root.textContent.trim())) return;
    finishing = true;
    observer.disconnect();
    clearTimeout(watchdog);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      root.removeAttribute('aria-busy');
      root.inert = false;
      overlay.remove();
      document.documentElement.classList.remove('gca-page-loading-active');
    }));
  }
  observer.observe(root, {childList:true, subtree:true, characterData:true});
  check();
})();
