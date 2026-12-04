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
      finish();
      return;
    }
    overlay.querySelector('p').textContent = 'O carregamento está demorando. Tente novamente.';
    const button = document.createElement('button');
    button.textContent = 'Recarregar página';
    button.onclick = () => window.location.reload();
    overlay.querySelector('.gca-loading-card').appendChild(button);
  }, 30000);

  function finish() {
    if (finishing) return;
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

  function check() {
    if (finishing || !root.children.length) return;
    if (root.querySelector('[data-gca-server-content]')) return;
    const loadingStatus = [...root.querySelectorAll('[role="status"]')]
      .some(node => /carregando/i.test(node.textContent || ''));
    if (loadingStatus) return;
    if (/^carregando/i.test(root.textContent.trim())) return;
    finish();
  }

  observer.observe(root, { childList: true, subtree: true, characterData: true });
  check();
})();
