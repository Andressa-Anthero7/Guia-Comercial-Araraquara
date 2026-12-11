/* One presentation video per paid establishment. */
class BusinessVideoElement extends HTMLElement {
  connectedCallback() {
    this.controller = new AbortController();
    this.load().catch(() => {
      if (this.isConnected && this.hasAttribute("editor")) this.textContent = "Não foi possível carregar o vídeo. Atualize a página.";
    });
  }
  disconnectedCallback() { this.controller?.abort(); }
  async load() {
    const slug = encodeURIComponent(this.getAttribute("slug"));
    const editor = this.hasAttribute("editor");
    const endpoint = "/api/" + (editor ? "advertiser" : "public") + "/video/" + slug + "/";
    const response = await fetch(endpoint, {signal: this.controller.signal, credentials: "same-origin", cache: "no-store"});
    if (response.status === 404 || response.status === 403) return;
    if (!response.ok) throw Error();
    const {video} = await response.json();
    if (!this.isConnected) return;
    if (editor) this.renderEditor(endpoint, video);
    else if (video) this.player(endpoint, video);
  }
  section() {
    this.style.display = "block";
    const section = document.createElement("section");
    section.style.cssText = "padding:12px 0;border-top:1px solid #dce2e8;color:#233746";
    const title = document.createElement("h3");
    title.textContent = "Vídeo de apresentação";
    title.style.cssText = "margin:0 0 8px;font-size:16px;font-weight:650";
    section.append(title); this.replaceChildren(section); return section;
  }
  player(endpoint, video) {
    const section = this.section();
    if (video.kind === "mp4") {
      const player = document.createElement("video");
      player.controls = true; player.playsInline = true; player.preload = "none";
      player.setAttribute("aria-label","Vídeo de apresentação da empresa");
      player.style.cssText = "width:100%;max-height:420px;background:#172532;border-radius:6px";
      player.src = endpoint + "mp4/"; section.append(player); return;
    }
    const play = document.createElement("button");
    play.type = "button"; play.textContent = "Assistir pelo YouTube";
    play.style.cssText = "color:#185abc;text-decoration:underline";
    play.onclick = () => {
      const frame = document.createElement("iframe");
      frame.title = "Vídeo de apresentação no YouTube"; frame.allowFullscreen = true;
      frame.style.cssText = "width:100%;aspect-ratio:16/9;border:0";
      frame.src = "https://www.youtube-nocookie.com/embed/" + encodeURIComponent(video.youtube);
      play.replaceWith(frame);
    };
    section.append(play);
  }
  renderEditor(endpoint, current) {
    const section = this.section();
    section.innerHTML += '<p data-current></p><p>Envie um MP4 de até 12 MB ou use um link do YouTube. O vídeo é salvo separadamente dos dados do cadastro.</p><div data-controls style="display:grid;gap:8px;margin:10px 0"><label>Origem do vídeo <select><option value="file">Arquivo MP4</option><option value="youtube">YouTube</option></select></label><input aria-label="Arquivo MP4" type="file" accept="video/mp4,.mp4"><input aria-label="Link do YouTube" type="url" placeholder="https://www.youtube.com/watch?v=..." hidden><div><button type="button" data-save>Salvar vídeo</button> <button type="button" data-remove>Remover vídeo</button></div></div><p role="status"></p>';
    const q = s => section.querySelector(s);
    const mode = q("select"), file = q('[type=file]'), link = q('[type=url]'), status = q('[role=status]');
    const remove = q('[data-remove]'), save = q('[data-save]');
    for (const button of [remove,save]) button.style.cssText = "border:1px solid #ccd6df;border-radius:5px;padding:5px 10px;background:white";
    const reflect = () => {
      q('[data-current]').textContent = current ? (current.youtube ? "Atual: YouTube · " + current.youtube : "Atual: MP4 · " + (current.size/1048576).toFixed(1) + " MB") : "Nenhum vídeo cadastrado.";
      remove.hidden = !current; link.hidden = mode.value === "file"; file.hidden = !link.hidden;
    };
    mode.onchange = reflect; reflect();
    async function persist(deleting) {
      const body = new FormData();
      if (!deleting && mode.value === "file") {
        if (!file.files[0] || file.files[0].size > 12*1048576) {status.textContent="Selecione um MP4 de até 12 MB.";return;}
        body.set("file",file.files[0]);
      } else if (!deleting) {
        if (!link.value.trim()) {status.textContent="Cole o link do vídeo.";return;}
        body.set("youtube",link.value.trim());
      }
      if (deleting && !window.confirm("Remover o vídeo deste estabelecimento?")) return;
      const controls = [mode,file,link,save,remove];
      controls.forEach(c=>c.disabled=true); status.textContent="Salvando…";
      try {
        await fetch("/api/auth/csrf/", {credentials:"same-origin"});
        const token = document.cookie.split("; ").find(v=>v.startsWith("csrftoken="))?.slice(10);
        const res = await fetch(endpoint,{method:deleting?"DELETE":"POST",credentials:"same-origin",headers:token?{"X-CSRFToken":token}:{},body:deleting?undefined:body});
        if (!res.ok) {const info=await res.json().catch(()=>({}));throw Error(info.detail || (res.status===413 ? "Arquivo acima do limite da hospedagem." : "Não foi possível salvar o vídeo."));}
        current = deleting ? null : (await res.json()).video;
        file.value="";link.value="";reflect();status.textContent=deleting?"Vídeo removido.":"Vídeo salvo.";
      } catch (err) {status.textContent=err.message;} finally {controls.forEach(c=>c.disabled=false);}
    }
    save.onclick=()=>persist(false);remove.onclick=()=>persist(true);
  }
}
customElements.define("gca-business-video", BusinessVideoElement);
