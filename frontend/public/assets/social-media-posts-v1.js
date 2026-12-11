(() => {
  const target = ".social-media-future, .social-media-posts-panel[data-social-posts-ready='true']";
  const api = "/api/social-media/posts/";
  if (!document.querySelector('link[data-social-posts-style]')) {
    const style = document.createElement("link");
    style.rel = "stylesheet";
    style.href = "/assets/social-media-posts-v1.css";
    style.dataset.socialPostsStyle = "true";
    document.head.appendChild(style);
  }
  const state = { posts: [], draft: null, imagePreview: "", busy: false, sharing: null, message: "", error: "" };
  const escape = value => String(value ?? "").replace(/[&<>"']/g, char => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
  const date = value => value ? new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "Ainda não compartilhada";
  const isSocialRoute = () => /\/backoffice\/gestao\/social-media\/?$/.test(location.pathname);

  function csrf() {
    return document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] ?? "";
  }

  async function request(url, options = {}) {
    const response = await fetch(url, { credentials: "same-origin", ...options, headers: { ...(options.headers || {}), ...(options.method ? { "X-CSRFToken": csrf() } : {}) } });
    const data = response.status === 204 ? null : await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(data?.detail || `Não foi possível concluir a operação (${response.status}).`);
    return data;
  }

  async function ensureCsrf() {
    await fetch("/api/auth/csrf/", { credentials: "same-origin" });
  }

  function editor() {
    if (!state.draft) return "";
    const draft = state.draft;
    return `<form class="smp-editor" data-form="post">
      <div class="smp-editor-heading"><strong>${draft.id ? "Editar publicação" : "Nova publicação"}</strong><button type="button" data-action="close" aria-label="Fechar">×</button></div>
      <div class="smp-editor-grid"><div class="smp-image-picker">
        ${state.imagePreview ? `<img class="smp-image-preview" src="${escape(state.imagePreview)}" alt="Prévia da publicação">` : `<div class="smp-image-placeholder">Imagem da publicação</div>`}
        <label class="smp-button smp-button-secondary">${state.busy ? "Preparando…" : state.imagePreview ? "Trocar imagem" : "Enviar imagem"}<input data-image type="file" accept="image/png,image/jpeg,image/webp" ${state.busy ? "disabled" : ""}></label>
      </div><div class="smp-fields">
        <label>Legenda<textarea name="caption" rows="4" maxlength="2000" placeholder="Escreva o texto da publicação.">${escape(draft.caption)}</textarea></label>
        <label>Texto do CTA<input name="cta_text" maxlength="100" required value="${escape(draft.cta_text)}" placeholder="Ex.: Confira, Saiba mais, Fale conosco"></label>
        <label>Link do CTA (opcional)<input name="cta_url" type="url" value="${escape(draft.cta_url)}" placeholder="https://..."></label>
        <div class="smp-editor-actions"><button type="button" class="smp-button smp-button-secondary" data-action="close">Cancelar</button><button class="smp-button smp-button-primary" type="submit" ${state.busy ? "disabled" : ""}>${state.busy ? "Salvando…" : "Salvar publicação"}</button></div>
      </div></div></form>`;
  }

  function list() {
    if (!state.posts.length) return `<p class="smp-empty">Nenhuma publicação criada. Adicione imagem, legenda e CTA para começar.</p>`;
    return `<div class="smp-list">${state.posts.map(post => `<article class="smp-card">
      <img class="smp-card-image" src="${escape(post.image_url)}" alt="Imagem da publicação">
      <div class="smp-card-content"><p>${escape(post.caption || "Sem legenda")}</p><strong>${escape(post.cta_text)}</strong>${post.cta_url ? `<a href="${escape(post.cta_url)}" target="_blank" rel="noopener noreferrer">${escape(post.cta_url)}</a>` : ""}<small>${post.share_count} compartilhamentos iniciados · ${date(post.last_shared_at)}</small></div>
      <div class="smp-card-actions"><button class="smp-button smp-button-primary" data-action="share" data-id="${post.id}" ${state.sharing === post.id ? "disabled" : ""}>${state.sharing === post.id ? "Abrindo…" : "Compartilhar"}</button><button class="smp-button smp-button-secondary" data-action="edit" data-id="${post.id}">Editar</button><button class="smp-button smp-button-delete" data-action="delete" data-id="${post.id}">Excluir</button></div>
    </article>`).join("")}</div>`;
  }

  function render() {
    const panel = document.querySelector(target);
    if (!panel || !isSocialRoute()) return;
    panel.classList.remove("social-media-future");
    panel.classList.add("social-media-posts-panel", "mg-panel");
    panel.innerHTML = `<div class="mg-panel-heading"><div><h2>Publicações</h2><span>${state.posts.length} no histórico · ${state.posts.reduce((sum, post) => sum + post.share_count, 0)} compartilhamentos iniciados</span></div><button class="mg-primary smp-new" data-action="new" type="button">+ Nova publicação</button></div>
      ${state.message ? `<p class="smp-message smp-success" role="status">${escape(state.message)}</p>` : ""}${state.error ? `<p class="smp-message smp-error" role="alert">${escape(state.error)}</p>` : ""}
      ${editor()}${state.loading ? `<p class="smp-empty">Carregando publicações…</p>` : list()}
      <p class="social-media-note">Compartilhar abre o seletor do aparelho com imagem e texto. O histórico registra ações iniciadas; métricas de alcance e engajamento dependem de integração oficial com as redes.</p>`;
  }

  async function refresh() {
    try { state.posts = await request(api); state.error = ""; }
    catch (error) { state.error = error.message || "Não foi possível carregar as publicações."; }
    state.loading = false;
    render();
  }

  function openEditor(post) {
    state.draft = post ? { id: post.id, caption: post.caption, cta_text: post.cta_text, cta_url: post.cta_url } : { caption: "", cta_text: "", cta_url: "" };
    state.imagePreview = post?.image_url || "";
    state.error = "";
    state.message = "";
    render();
  }

  async function prepareImage(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) throw new Error("Escolha um arquivo de imagem.");
    if (file.size > 12 * 1024 * 1024) throw new Error("A imagem deve ter no máximo 12 MB.");
    const source = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => typeof reader.result === "string" ? resolve(reader.result) : reject(new Error("Não foi possível ler a imagem."));
      reader.onerror = () => reject(new Error("Não foi possível ler a imagem."));
      reader.readAsDataURL(file);
    });
    const image = new Image();
    image.src = source;
    await image.decode();
    const scale = Math.min(1, 1600 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(image.naturalWidth * scale);
    canvas.height = Math.round(image.naturalHeight * scale);
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Não foi possível preparar a imagem.");
    context.fillStyle = "#fff";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    state.draft.image_data = canvas.toDataURL("image/jpeg", 0.86);
    state.imagePreview = state.draft.image_data;
  }

  async function save(form) {
    const values = Object.fromEntries(new FormData(form));
    state.draft = { ...state.draft, caption: values.caption, cta_text: values.cta_text, cta_url: values.cta_url };
    if (!state.imagePreview) throw new Error("Adicione uma imagem para a publicação.");
    if (!state.draft.cta_text.trim()) throw new Error("Informe o texto do CTA.");
    state.busy = true;
    state.error = "";
    render();
    await ensureCsrf();
    const draft = state.draft;
    const result = draft.id
      ? await request(`${api}${draft.id}/`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) })
      : await request(api, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(draft) });
    state.posts = [result, ...state.posts.filter(post => post.id !== result.id)];
    state.draft = null;
    state.busy = false;
    state.message = draft.id ? "Publicação atualizada." : "Publicação criada.";
    render();
  }

  async function share(post) {
    state.sharing = post.id;
    state.error = "";
    render();
    try {
      const response = await fetch(post.image_url, { credentials: "same-origin" });
      if (!response.ok) throw new Error("Não foi possível carregar a imagem para compartilhar.");
      const blob = await response.blob();
      const file = new File([blob], `guia-comercial-${post.id}.jpg`, { type: blob.type || "image/jpeg" });
      if (!navigator.share || !navigator.canShare?.({ files: [file] })) throw new Error("Este navegador não permite compartilhar imagens. Abra o backoffice em um celular compatível com o seletor do sistema.");
      await navigator.share({ files: [file], title: post.cta_text, text: [post.caption, post.cta_text, post.cta_url].filter(Boolean).join("\n\n") });
      await ensureCsrf();
      const updated = await request(`${api}${post.id}/`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      state.posts = state.posts.map(item => item.id === post.id ? updated : item);
      state.message = "A ação de compartilhamento foi registrada.";
    } catch (error) {
      if (error?.name !== "AbortError") state.error = error.message || "Não foi possível compartilhar a publicação.";
    } finally {
      state.sharing = null;
      render();
    }
  }

  async function mount() {
    if (!isSocialRoute()) return;
    const statsImageLabel = document.querySelector(".social-media-stats .social-media-stat:nth-child(3) > span");
    if (statsImageLabel) statsImageLabel.textContent = "Imagem do Compartilhar";
    const coverHeading = [...document.querySelectorAll(".social-media-page h2")].find(node => /imagem de compartilhamento/i.test(node.textContent || ""));
    if (coverHeading) coverHeading.textContent = "Imagem do Compartilhar";
    const coverHelp = document.querySelector(".social-media-cover-controls > p");
    if (coverHelp) coverHelp.textContent = "Imagem que será compartilhada junto com o CTA.";
    const panel = document.querySelector(target);
    if (!panel || panel.dataset.socialPostsReady === "true") return;
    panel.dataset.socialPostsReady = "true";
    state.loading = true;
    render();
    await refresh();
  }

  function onClick(event) {
    const button = event.target.closest("[data-action]");
    if (!button) return;
    const action = button.dataset.action;
    const post = state.posts.find(item => item.id === Number(button.dataset.id));
    if (action === "new") openEditor();
    if (action === "close") { state.draft = null; state.error = ""; render(); }
    if (action === "edit" && post) openEditor(post);
    if (action === "share" && post) void share(post);
    if (action === "delete" && post && window.confirm("Excluir esta publicação? Essa ação não pode ser desfeita.")) {
      void (async () => {
        try { await ensureCsrf(); await request(`${api}${post.id}/`, { method: "DELETE" }); state.posts = state.posts.filter(item => item.id !== post.id); state.message = "Publicação excluída."; }
        catch (error) { state.error = error.message || "Não foi possível excluir a publicação."; }
        render();
      })();
    }
  }

  document.addEventListener("click", onClick);
  document.addEventListener("submit", event => {
    if (event.target.matches('[data-form="post"]')) {
      event.preventDefault();
      void save(event.target).catch(error => { state.error = error.message || "Não foi possível salvar a publicação."; state.busy = false; render(); });
    }
  });
  document.addEventListener("input", event => {
    const field = event.target;
    if (field.form?.matches('[data-form="post"]') && state.draft && field.name in state.draft) state.draft[field.name] = field.value;
  });
  document.addEventListener("change", event => {
    if (event.target.matches("[data-image]")) {
      state.busy = true;
      void prepareImage(event.target.files?.[0]).then(() => { state.busy = false; render(); }).catch(error => { state.busy = false; state.error = error.message; render(); });
    }
  });
  const observer = new MutationObserver(() => { void mount(); });
  observer.observe(document.documentElement, { childList: true, subtree: true });
  window.addEventListener("popstate", () => { void mount(); });
  void mount();
})();
