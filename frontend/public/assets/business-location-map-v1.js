(() => {
  const maps = "iframe[id='landing-maps-embed'], iframe[id='modal-maps-embed']";

  function applyLocalMapContext() {
    document.querySelectorAll(maps).forEach((frame) => {
      const section = frame.closest("section");
      const address = section?.querySelector("address");
      if (!address) return;

      const lines = [...address.querySelectorAll("span span")]
        .map((line) => line.textContent.trim())
        .filter(Boolean);
      if (!lines.length) return;

      const query = [...lines, "Brasil"].join(", ");
      const embed = new URL("https://www.google.com/maps");
      embed.searchParams.set("output", "embed");
      embed.searchParams.set("q", query);
      embed.searchParams.set("z", "15");
      if (frame.src !== embed.href) frame.src = embed.href;

      const redirect = section.querySelector("a[id$='-maps-redirect']");
      if (redirect) {
        const search = new URL("https://www.google.com/maps/search/");
        search.searchParams.set("api", "1");
        search.searchParams.set("query", query);
        if (redirect.href !== search.href) redirect.href = search.href;
      }
    });
  }

  applyLocalMapContext();
  new MutationObserver(applyLocalMapContext).observe(document.documentElement, {
    childList: true,
    subtree: true,
  });
})();
