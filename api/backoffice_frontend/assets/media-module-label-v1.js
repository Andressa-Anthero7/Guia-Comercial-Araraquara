// Management renders its navigation after the staff session is ready.
(() => {
  if (!/^\/backoffice(?:\/|$)/.test(location.pathname)) return;
  function markMediaModule() {
    for (const button of document.querySelectorAll(".mg-sidebar nav button")) {
      if (button.textContent.trim() !== "Anúncios e mídias") continue;
      const badge = document.createElement("span");
      badge.className = "gca-new-label";
      badge.textContent = "Novo";
      button.insertBefore(badge, button.querySelector("svg"));
      return;
    }
  }
  const root = document.getElementById("root");
  if (root) {
    markMediaModule();
    new MutationObserver(markMediaModule).observe(root, { childList: true, subtree: true });
  }
})();
