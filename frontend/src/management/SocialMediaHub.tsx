import { useEffect, useState } from "react";
import { ArrowUpRight, Check, Facebook, ImagePlus, Instagram, Link2, LoaderCircle, Pencil, Plus, Save, Share2, Trash2, X } from "lucide-react";
import { getSocialMediaSettings, loadSocialMediaSettings, saveSocialMediaSettings, type SocialMediaSettings } from "../utils/socialMedia";
import { createSocialPost, deleteSocialPost, loadSocialPosts, recordSocialPostShare, updateSocialPost, type SocialPost, type SocialPostDraft } from "../utils/socialPosts";

const GUIDE_URL = "https://guiacomararaquara.com.br";

function shareToFacebook(shareText: string) {
  const url = new URL("https://www.facebook.com/sharer/sharer.php");
  url.searchParams.set("u", GUIDE_URL);
  url.searchParams.set("quote", shareText);
  window.open(url.toString(), "_blank", "width=640,height=480");
}

function shareToInstagram() {
  // Instagram não suporta compartilhamento direto via web.
  // Abrimos o perfil para o usuário acessar o app.
  window.open("https://www.instagram.com/guiacomararaquara/", "_blank", "width=640,height=480");
}

const emptyPost: SocialPostDraft = { caption: "", cta_text: "", cta_url: "" };

function formatSharedAt(value: string | null) {
  return value ? new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" }).format(new Date(value)) : "Ainda não compartilhada";
}

export function SocialMediaHub() {
  const [settings, setSettings] = useState<SocialMediaSettings>(getSocialMediaSettings);
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);
  const [coverBusy, setCoverBusy] = useState(false);
  const [coverError, setCoverError] = useState("");
  const [saveError, setSaveError] = useState("");
  const [loading, setLoading] = useState(true);
  const [posts, setPosts] = useState<SocialPost[]>([]);
  const [postsLoading, setPostsLoading] = useState(true);
  const [editingPost, setEditingPost] = useState<SocialPost | null | undefined>(undefined);
  const [postDraft, setPostDraft] = useState<SocialPostDraft>(emptyPost);
  const [postPreview, setPostPreview] = useState("");
  const [postBusy, setPostBusy] = useState(false);
  const [sharingPostId, setSharingPostId] = useState<number | null>(null);
  const [postError, setPostError] = useState("");
  const [postNotice, setPostNotice] = useState("");
  const [activeSection, setActiveSection] = useState<"posts" | "channels" | "share">("posts");

  useEffect(() => {
    void loadSocialMediaSettings().then(value => { setSettings(value); setLoading(false); });
  }, []);

  const refreshPosts = () => loadSocialPosts().then(value => { setPosts(value); setPostsLoading(false); }).catch(error => {
    setPostError(error instanceof Error ? error.message : "Não foi possível carregar as publicações.");
    setPostsLoading(false);
  });

  useEffect(() => { void refreshPosts(); }, []);

  const update = (change: Partial<SocialMediaSettings>) => {
    setSettings(current => ({ ...current, ...change }));
    setSaved(false);
  };

  const save = async () => {
    setSaveError("");
    setSaving(true);
    try {
      setSettings(await saveSocialMediaSettings(settings));
      setSaved(true);
    } catch (error) {
      setSaveError(error instanceof Error ? error.message : "Não foi possível salvar as configurações.");
    } finally {
      setSaving(false);
    }
  };

  const uploadCover = async (file?: File) => {
    if (!file) return;
    setCoverError("");
    if (!file.type.startsWith("image/")) { setCoverError("Escolha um arquivo de imagem."); return; }
    if (file.size > 12 * 1024 * 1024) { setCoverError("A imagem deve ter no máximo 12 MB."); return; }
    setCoverBusy(true);
    try {
      const image = new Image();
      image.src = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => typeof reader.result === "string" ? resolve(reader.result) : reject(new Error("Não foi possível ler a imagem."));
        reader.onerror = () => reject(new Error("Não foi possível ler a imagem."));
        reader.readAsDataURL(file);
      });
      await image.decode();
      const canvas = document.createElement("canvas");
      canvas.width = 1200;
      canvas.height = 630;
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Não foi possível preparar a imagem.");
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      const scale = Math.min(canvas.width / image.naturalWidth, canvas.height / image.naturalHeight);
      const width = image.naturalWidth * scale;
      const height = image.naturalHeight * scale;
      context.drawImage(image, (canvas.width - width) / 2, (canvas.height - height) / 2, width, height);
      update({ coverImageDataUrl: canvas.toDataURL("image/jpeg", 0.82) });
    } catch (error) {
      setCoverError(error instanceof Error ? error.message : "Não foi possível preparar a imagem.");
    } finally {
      setCoverBusy(false);
    }
  };

  const uploadPostImage = async (file?: File) => {
    if (!file) return;
    setPostError("");
    if (!file.type.startsWith("image/")) { setPostError("Escolha um arquivo de imagem."); return; }
    if (file.size > 12 * 1024 * 1024) { setPostError("A imagem deve ter no máximo 12 MB."); return; }
    setPostBusy(true);
    try {
      const source = await new Promise<string>((resolve, reject) => {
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
      const imageData = canvas.toDataURL("image/jpeg", 0.86);
      setPostDraft(current => ({ ...current, image_data: imageData }));
      setPostPreview(imageData);
    } catch (error) {
      setPostError(error instanceof Error ? error.message : "Não foi possível preparar a imagem.");
    } finally {
      setPostBusy(false);
    }
  };

  const startPost = (post?: SocialPost) => {
    setEditingPost(post ?? null);
    setPostDraft(post ? { caption: post.caption, cta_text: post.cta_text, cta_url: post.cta_url } : emptyPost);
    setPostPreview(post?.image_url ?? "");
    setPostError("");
    setPostNotice("");
  };

  const savePost = async () => {
    if (!postPreview) { setPostError("Adicione uma imagem para a publicação."); return; }
    if (!postDraft.cta_text.trim()) { setPostError("Informe o texto do CTA."); return; }
    setPostBusy(true);
    setPostError("");
    try {
      const result = editingPost?.id
        ? await updateSocialPost(editingPost.id, postDraft)
        : await createSocialPost(postDraft);
      setPosts(current => [result, ...current.filter(item => item.id !== result.id)]);
      setEditingPost(undefined);
      setPostNotice(editingPost?.id ? "Publicação atualizada." : "Publicação criada.");
    } catch (error) {
      setPostError(error instanceof Error ? error.message : "Não foi possível salvar a publicação.");
    } finally {
      setPostBusy(false);
    }
  };

  const sharePost = async (post: SocialPost) => {
    setSharingPostId(post.id);
    setPostError("");
    setPostNotice("");
    try {
      const response = await fetch(post.image_url);
      if (!response.ok) throw new Error("Não foi possível carregar a imagem para compartilhar.");
      const blob = await response.blob();
      const file = new File([blob], `guia-comercial-${post.id}.jpg`, { type: blob.type || "image/jpeg" });
      const text = [post.caption, post.cta_text, post.cta_url].filter(Boolean).join("\n\n");
      const data = { files: [file], title: post.cta_text, text };
      if (!navigator.share || !navigator.canShare?.({ files: [file] })) {
        throw new Error("Este navegador não permite compartilhar a imagem diretamente. Abra o backoffice em um celular compatível com o compartilhamento do sistema.");
      }
      await navigator.share(data);
      const updated = await recordSocialPostShare(post.id);
      setPosts(current => current.map(item => item.id === updated.id ? updated : item));
      setPostNotice("Seletor de compartilhamento aberto. A ação foi registrada.");
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setPostError(error instanceof Error ? error.message : "Não foi possível compartilhar a publicação.");
    } finally {
      setSharingPostId(null);
    }
  };

  const removePost = async (post: SocialPost) => {
    if (!window.confirm("Excluir esta publicação? Essa ação não pode ser desfeita.")) return;
    setPostError("");
    try {
      await deleteSocialPost(post.id);
      setPosts(current => current.filter(item => item.id !== post.id));
      setPostNotice("Publicação excluída.");
    } catch (error) {
      setPostError(error instanceof Error ? error.message : "Não foi possível excluir a publicação.");
    }
  };

  const activeChannels = Number(settings.facebookEnabled) + Number(settings.instagramEnabled);

  return <div className="social-media-page">
    <header className="mg-page-heading">
      <div>
        <p className="mg-eyebrow">CONFIGURAÇÕES DO GUIA</p>
        <h1>Mídias Sociais</h1>
        <p>Gerencie os canais públicos e os metadados de compartilhamento do Guia.</p>
      </div>
      <button type="button" onClick={() => void save()} disabled={loading || coverBusy || saving} className="mg-primary">{saving ? <><LoaderCircle size={16} className="animate-spin" />Salvando…</> : saved ? <><Check size={16} />Salvo</> : <><Save size={16} />Salvar alterações</>}</button>
    </header>

    <section className="mg-stats social-media-stats" aria-label="Resumo de mídias sociais">
      <div className="social-media-stat"><span>Canais ativos</span><strong>{activeChannels}</strong><small>Facebook e Instagram</small></div>
      <div className="social-media-stat"><span>Compartilhamento</span><strong><Share2 size={16} />Página inicial</strong><small>Link oficial do Guia</small></div>
      <div className="social-media-stat"><span>Imagem do Compartilhar</span><strong>{settings.coverImageDataUrl || settings.coverImageUrl ? "Configurada" : "Pendente"}</strong><small>Prévia de links compartilhados</small></div>
    </section>

    <nav className="social-media-workflow" aria-label="Fluxo de midias sociais">
      <button type="button" className={activeSection === "posts" ? "active" : ""} onClick={() => setActiveSection("posts")}>
        <span>1</span><strong>Publicacoes</strong><small>Criar, editar e compartilhar</small>
      </button>
      <button type="button" className={activeSection === "channels" ? "active" : ""} onClick={() => setActiveSection("channels")}>
        <span>2</span><strong>Canais</strong><small>Facebook e Instagram</small>
      </button>
      <button type="button" className={activeSection === "share" ? "active" : ""} onClick={() => setActiveSection("share")}>
        <span>3</span><strong>Compartilhamento</strong><small>Imagem e texto do link</small>
      </button>
    </nav>

    {activeSection === "posts" && <section className="mg-panel social-media-posts-panel">
      <div className="mg-panel-heading">
        <div><h2>Publicações</h2><span>{posts.length} no histórico · {posts.reduce((total, post) => total + post.share_count, 0)} compartilhamentos iniciados</span></div>
        <button type="button" className="mg-primary" onClick={() => startPost()}><Plus size={16} />Nova publicação</button>
      </div>
      {postNotice && <p className="social-media-message success" role="status"><Check size={16} />{postNotice}</p>}
      {postError && <p className="social-media-message error" role="alert">{postError}</p>}

      {editingPost !== undefined && <div className="social-post-editor">
        <div className="social-post-editor-heading"><strong>{editingPost?.id ? "Editar publicação" : "Nova publicação"}</strong><button type="button" onClick={() => { setEditingPost(undefined); setPostError(""); }} aria-label="Fechar editor"><X size={18} /></button></div>
        <div className="social-post-editor-grid">
          <div className="social-post-image-control">
            {postPreview ? <img src={postPreview} alt="Prévia da imagem da publicação" /> : <div><ImagePlus size={28} /><span>Adicione a imagem da publicação</span></div>}
            <label className="mg-secondary social-media-upload"><ImagePlus size={16} />{postBusy ? "Preparando…" : postPreview ? "Trocar imagem" : "Enviar imagem"}<input type="file" accept="image/png,image/jpeg,image/webp" disabled={postBusy} onChange={event => { void uploadPostImage(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} /></label>
          </div>
          <div className="social-post-fields">
            <label><span>Legenda</span><textarea rows={4} maxLength={2000} value={postDraft.caption ?? ""} onChange={event => setPostDraft(current => ({ ...current, caption: event.target.value }))} placeholder="Escreva o texto da publicação." /></label>
            <label><span>Texto do CTA</span><input maxLength={100} value={postDraft.cta_text} onChange={event => setPostDraft(current => ({ ...current, cta_text: event.target.value }))} placeholder="Ex.: Confira, Saiba mais, Fale conosco" /></label>
            <label><span>Link do CTA (opcional)</span><input type="url" value={postDraft.cta_url ?? ""} onChange={event => setPostDraft(current => ({ ...current, cta_url: event.target.value }))} placeholder="https://..." /></label>
            <div className="social-post-editor-actions"><button type="button" className="mg-secondary" onClick={() => { setEditingPost(undefined); setPostError(""); }}>Cancelar</button><button type="button" className="mg-primary" disabled={postBusy} onClick={() => void savePost()}>{postBusy ? <><LoaderCircle size={15} className="animate-spin" />Salvando…</> : <><Save size={15} />Salvar publicação</>}</button></div>
          </div>
        </div>
      </div>}

      {postsLoading ? <p className="social-post-empty">Carregando publicações…</p> : posts.length === 0 ? <p className="social-post-empty">Nenhuma publicação criada. Adicione imagem, legenda e CTA para começar.</p> : <div className="social-post-list">{posts.map(post => <article className="social-post-card" key={post.id}>
        <img className="social-post-card-image" src={post.image_url} alt="Imagem da publicação" />
        <div className="social-post-card-content">
          <p className="social-post-caption">{post.caption || "Sem legenda"}</p>
          <strong>{post.cta_text}</strong>
          {post.cta_url && <a href={post.cta_url} target="_blank" rel="noopener noreferrer">{post.cta_url}<ArrowUpRight size={13} /></a>}
          <small>{post.share_count} compartilhamentos iniciados · {formatSharedAt(post.last_shared_at)}</small>
        </div>
        <div className="social-post-actions">
          <button type="button" className="mg-primary" disabled={sharingPostId === post.id} onClick={() => void sharePost(post)}>{sharingPostId === post.id ? <LoaderCircle size={15} className="animate-spin" /> : <Share2 size={15} />}Compartilhar</button>
          <button type="button" className="mg-secondary" onClick={() => startPost(post)} aria-label="Editar publicação"><Pencil size={15} />Editar</button>
          <button type="button" className="social-media-remove" onClick={() => void removePost(post)} aria-label="Excluir publicação"><Trash2 size={15} />Excluir</button>
        </div>
      </article>)}</div>}
      <p className="social-media-note"><Share2 size={15} />Compartilhar abre o seletor do aparelho com imagem e texto. O histórico registra quando o seletor confirma o envio; métricas de alcance e engajamento dependem de integração oficial com as redes.</p>
     </section>}

    {activeSection === "channels" && <section className="mg-panel">
      <div className="mg-panel-heading"><h2>Canais públicos</h2><span>Visibilidade no site</span></div>
      <div className="social-media-channel-list">
        <article className="social-media-channel">
          <span className="social-media-channel-icon facebook"><Facebook size={19} /></span>
          <div className="social-media-channel-info"><strong>Facebook</strong><small>Compartilhar o site do Guia</small></div>
          <label className="social-media-switch"><input type="checkbox" checked={settings.facebookEnabled} onChange={event => update({ facebookEnabled: event.target.checked })} /><span>Ativo</span></label>
          <button type="button" className="mg-secondary social-media-share-btn" onClick={() => shareToFacebook(settings.shareText)} aria-label="Compartilhar Guia no Facebook"><Share2 size={15} />Compartilhar no Facebook</button>
        </article>
        <article className="social-media-channel">
          <span className="social-media-channel-icon instagram"><Instagram size={19} /></span>
          <div className="social-media-channel-info"><strong>Instagram</strong><small>Perfil oficial e CTA “Siga-nos”</small></div>
          <label className="social-media-switch"><input type="checkbox" checked={settings.instagramEnabled} onChange={event => update({ instagramEnabled: event.target.checked })} /><span>Ativo</span></label>
          <label className="social-media-profile"><span>Link do perfil</span><input type="url" value={settings.instagramUrl} onChange={event => update({ instagramUrl: event.target.value })} placeholder="https://www.instagram.com/seuperfil/" /><a href={settings.instagramUrl} target="_blank" rel="noopener noreferrer" aria-label="Abrir perfil do Instagram"><ArrowUpRight size={16} /></a></label>
          <button type="button" className="mg-secondary social-media-share-btn" onClick={shareToInstagram} aria-label="Abrir Instagram do Guia"><Share2 size={15} />Abrir Instagram</button>
        </article>
      </div>
      {saved && <p className="social-media-message success" role="status"><Check size={16} />Alterações salvas e aplicadas ao site.</p>}
      {saveError && <p className="social-media-message error" role="alert">{saveError}</p>}
      <p className="social-media-note"><Link2 size={15} />As configurações dos canais são compartilhadas pela equipe. Credenciais e integrações oficiais podem ser adicionadas quando forem implementadas.</p>
     </section>}

    {activeSection === "share" && <section className="mg-panel">
      <div className="mg-panel-heading"><h2>Imagem do Compartilhar</h2><span>Open Graph · 1200 × 630</span></div>
      <div className="social-media-cover">
        <div className="social-media-cover-controls">
          <p>Imagem que será compartilhada junto com o CTA.</p>
          <label className="social-media-share-text"><span>Texto que acompanha o CTA</span><textarea value={settings.shareText} maxLength={300} rows={3} onChange={event => update({ shareText: event.target.value })} placeholder="Escreva a mensagem que acompanhará o link compartilhado." /></label>
          <label className="mg-secondary social-media-upload"><ImagePlus size={16} />{coverBusy ? "Preparando imagem…" : "Enviar imagem de capa"}<input type="file" accept="image/*" disabled={coverBusy} onChange={event => { void uploadCover(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} /></label>
          {(settings.coverImageDataUrl || settings.coverImageUrl) && <button type="button" onClick={() => update({ coverImageDataUrl: "", coverImageUrl: "" })} className="social-media-remove"><Trash2 size={15} />Remover imagem</button>}
          <small>JPG, PNG ou WebP, até 12 MB. A imagem é ajustada sem corte.</small>
          {coverError && <p className="social-media-message error" role="alert">{coverError}</p>}
        </div>
        <div className="social-media-preview-wrap" aria-label="Prévia da imagem do compartilhamento">
          <div className="social-media-preview-heading"><strong>Prévia da imagem que será compartilhada</strong><span>Formato final · 1200 × 630</span></div>
          <div className="social-media-preview">
            <div>{settings.coverImageDataUrl || settings.coverImageUrl ? <img src={settings.coverImageDataUrl || settings.coverImageUrl} alt="Prévia da imagem de compartilhamento" /> : <img src="/assets/brand-logo.svg" alt="Imagem padrão do Guia Comercial Araraquara" />}</div>
          <small>guiacomararaquara.com.br</small>
          <strong>{settings.shareText || "Texto que acompanhará o link compartilhado"}</strong>
          </div>
        </div>
      </div>
     </section>}

    {activeSection === "share" && <section className="mg-panel social-media-future">
      <div className="mg-panel-heading"><h2>Integrações</h2><span>Planejamento</span></div>
      <div className="social-media-integration-list"><span>Publicações</span><span>Métricas</span><span>Conexões oficiais</span></div>
     </section>}
  </div>;
}
