import type { Business } from "../types";

export const GUIDE_ORIGIN = "https://guiacomararaquara.com.br";
export const GUIDE_TITLE = "Guia Comercial Araraquara | Comércios e serviços locais";
export const GUIDE_DESCRIPTION = "Encontre comércios, empresas e serviços em Araraquara. Consulte contatos, endereços, ofertas e avaliações no Guia Comercial Araraquara.";

export function businessPath(business: Pick<Business, "slug" | "id">) {
  return `/empresa/${encodeURIComponent(business.slug || business.id)}/`;
}

export function hasBusinessPage(business: Business) {
  return business.planType === "paid" && (business.benefits?.includes_custom_page ?? true);
}

export function businessViewUrl(business: Business) {
  if (!hasBusinessPage(business)) return `/?visualizar=${encodeURIComponent(business.slug || business.id)}`;
  return business.publicSubdomain && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(business.publicSubdomain)
    ? `https://${business.publicSubdomain}.guiacomararaquara.com.br/`
    : businessPath(business);
}

export function businessShareUrl(business: Business) {
  // Share the canonical page that returns server-rendered Open Graph metadata.
  if (hasBusinessPage(business)) return businessPath(business);
  return `/?visualizar=${encodeURIComponent(business.slug || business.id)}`;
}

export function setSearchMetadata(title: string, description: string, canonical?: string, noindex = false, image?: string) {
  document.title = title;
  for (const [attribute, name, content] of [
    ["name", "description", description], ["name", "robots", noindex ? "noindex, follow" : "index, follow"],
    ["property", "og:title", title], ["property", "og:description", description],
    ["name", "twitter:card", image ? "summary_large_image" : "summary"],
    ["name", "twitter:title", title], ["name", "twitter:description", description],
  ]) {
    let meta = document.querySelector<HTMLMetaElement>(`meta[${attribute}="${name}"]`);
    if (!meta) { meta = document.createElement("meta"); meta.setAttribute(attribute, name); document.head.appendChild(meta); }
    meta.content = content;
  }
  for (const [attribute, name] of [["property", "og:image"], ["property", "og:image:secure_url"], ["name", "twitter:image"]] as const) {
    const selector = `meta[${attribute}="${name}"]`;
    let meta = document.querySelector<HTMLMetaElement>(selector);
    if (!image) { meta?.remove(); continue; }
    if (!meta) { meta = document.createElement("meta"); meta.setAttribute(attribute, name); document.head.appendChild(meta); }
    meta.content = image;
  }
  if (canonical) {
    let link = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
    if (!link) { link = document.createElement("link"); link.rel = "canonical"; document.head.appendChild(link); }
    link.href = canonical;
    let og = document.querySelector<HTMLMetaElement>('meta[property="og:url"]');
    if (!og) { og = document.createElement("meta"); og.setAttribute("property", "og:url"); document.head.appendChild(og); }
    og.content = canonical;
  } else {
    document.querySelector('link[rel="canonical"]')?.remove();
    document.querySelector('meta[property="og:url"]')?.remove();
  }
}

export function setBusinessMetadata(business: Business) {
  const text = business.description.replace(/\s+/g, " ").trim();
  const description = text.length > 160 ? text.slice(0, 157).replace(/\s+\S*$/, "") + "…" : text;
  setSearchMetadata(`${business.name} em ${business.city || "Araraquara"} | Guia Comercial Araraquara`, description || `Conheça ${business.name} em ${business.city || "Araraquara"}. Consulte endereço, contatos e serviços no Guia Comercial Araraquara.`, GUIDE_ORIGIN + businessPath(business), false, business.images?.[0] || business.image);
}
