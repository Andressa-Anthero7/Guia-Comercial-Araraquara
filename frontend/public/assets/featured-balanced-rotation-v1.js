(() => {
  const words = new Uint32Array(2);
  if (typeof crypto !== "undefined" && crypto.getRandomValues) {
    crypto.getRandomValues(words);
  } else {
    words[0] = Math.floor(Math.random() * 0x200000);
    words[1] = Math.floor(Math.random() * 0x100000000);
  }
  const visitSeed = (words[0] & 0x1fffff) * 0x100000000 + words[1];
  const originalFetch = window.fetch.bind(window);

  window.fetch = (input, init) => {
    try {
      const isRequest = input instanceof Request;
      const url = new URL(isRequest ? input.url : String(input), window.location.href);
      if (url.origin === window.location.origin && /\/api\/businesses\/directory\/?$/.test(url.pathname)) {
        url.searchParams.set("order_seed", String(visitSeed));
        input = isRequest ? new Request(url.href, input) : url.href;
      }
    } catch {
      // Keep unrelated fetches untouched.
    }
    return originalFetch(input, init);
  };

  try {
    window.sessionStorage.removeItem("gca-public-directory-v1");
  } catch {
    // Directory caching is optional.
  }
})();
