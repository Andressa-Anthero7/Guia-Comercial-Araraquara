import { useEffect, useRef, useState } from "react";
import { Business } from "../types";
import { AdvertisementPreviewSummary } from "./AdvertisementPreviewSummary";
import { Star, MapPin, ArrowUpRight, BadgeCheck, Link2 } from "lucide-react";
import { useCategories } from "../categories";
import { businessShareUrl, businessViewUrl, hasBusinessPage } from "../utils/organicSearch";
import { trackBusinessEvent, trackBusinessImpression } from "../utils/businessMetrics";

interface BusinessCardProps {
  key?: string;
  business: Business;
  onOpenDetails: (business: Business) => void;
  preview?: boolean;
  previewVideo?: string;
  previewTitle?: string;
  previewShortDescription?: string;
  previewDescription?: string;
  previewCallToAction?: string;
}

export function BusinessCard({ business, onOpenDetails, preview = false, previewVideo, previewTitle, previewShortDescription, previewDescription, previewCallToAction }: BusinessCardProps) {
  const cardRef = useRef<HTMLDivElement>(null);
  const [copied, setCopied] = useState(false);
  const [shareFeedback, setShareFeedback] = useState("");
  const CATEGORIES = useCategories();
  const category = CATEGORIES.find((item) => item.slug === business.category);
  const categoryName = category ? category.name : business.category;
  const locationLabel = business.neighborhood?.trim() || business.city?.trim();
  const publicSince = business.publishedAt || business.createdAt;
  const daysSincePublic = publicSince ? (Date.now() - new Date(publicSince).getTime()) / 86_400_000 : Number.POSITIVE_INFINITY;
  const isNewAdvertiser = Number.isFinite(daysSincePublic) && daysSincePublic >= 0 && daysSincePublic <= 30;
  const coverImage = business.images?.[0] || business.image;
  const waMessage = encodeURIComponent(
    "Ola! Vi seu anuncio no Guia Comercial Araraquara e gostaria de mais informacoes."
  );
  const whatsappUrl = `https://wa.me/${business.whatsapp}?text=${waMessage}`;
  const paidPageUrl = business.isFeatured
    && business.planType === "paid"
    && (business.benefits?.includes_custom_page ?? true)
    && business.publicSubdomain
    && /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(business.publicSubdomain)
    ? `https://${business.publicSubdomain}.guiacomararaquara.com.br/`
    : null;
  const shareUrl = new URL(businessShareUrl(business), "https://guiacomararaquara.com.br").href;
  const encodedUrl = encodeURIComponent(shareUrl);

  useEffect(() => {
    const card = cardRef.current;
    if (preview || !card || !business.slug || !("IntersectionObserver" in window)) return;
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting && entry.intersectionRatio >= 0.25) {
        trackBusinessImpression(business.slug);
        observer.disconnect();
      }
    }, { threshold: 0.25 });
    observer.observe(card);
    return () => observer.disconnect();
  }, [business.slug]);
  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setShareFeedback("Link copiado.");
      window.setTimeout(() => setCopied(false), 2000);
      window.setTimeout(() => setShareFeedback(""), 4000);
    } catch {
      window.prompt("Copie o link da empresa:", shareUrl);
    }
  };
  return (
    <div
      ref={cardRef}
      className={`group relative z-0 flex flex-col overflow-hidden rounded-2xl border transition-all duration-200 hover:z-20 focus-within:z-20 hover:-translate-y-1 hover:shadow-lg ${business.isFeatured ? "featured-glass-card" : "border-stone-200 bg-white hover:border-stone-300"} ${preview ? "pointer-events-none" : ""}`}
      id={`business-card-${business.id}`}
    >
      <div
        className={`relative w-full overflow-hidden bg-stone-100 ${
          business.imageDisplay === "full" ? "aspect-square" : preview && !previewVideo ? "aspect-[1/1]" : "aspect-[4/3]"
        }`}
      >
        {previewVideo ? <video
          src={previewVideo}
          muted
          loop
          autoPlay
          playsInline
          className={`h-full w-full transition-transform duration-500 ${business.imageDisplay === "cover" ? "object-cover" : "object-contain"}`}
          aria-label={`Prévia do vídeo de ${business.name}`}
        /> : <img
          src={coverImage}
          alt={business.name}
          loading="lazy"
          className={`h-full w-full transition-transform duration-500 group-hover:scale-105 ${
            business.imageDisplay === "cover" ? "object-cover" : "object-contain"
          }`}
          referrerPolicy="no-referrer"
        />}
        {business.isFeatured && (
          <span className="gca-featured-cover-label" aria-label="Anunciante em destaque" title="Anunciante em destaque">
            <span aria-hidden="true">✦</span>
            DESTAQUE
          </span>
        )}

      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className={`flex items-center justify-between gap-3 text-xs font-semibold ${business.isFeatured ? "text-stone-700" : "text-stone-500"}`}>
          <div className="flex items-center space-x-1 text-amber-500">
            <Star className="h-4 w-4 fill-amber-400 text-amber-500" />
            <span className="font-bold text-stone-900">{business.rating.toFixed(1)}</span>
            <span className={`font-normal ${business.isFeatured ? "text-stone-700" : "text-stone-400"}`}>({business.reviewsCount})</span>
          </div>
          {locationLabel && <div className="flex min-w-0 items-center space-x-1" aria-label={`Bairro: ${locationLabel}`}>
            <MapPin className="h-3.5 w-3.5 shrink-0 text-stone-400" />
            <span className="truncate">{locationLabel}</span>
          </div>}
        </div>

        <h3 className={`mt-2 flex min-w-0 items-center gap-1.5 text-lg font-bold tracking-tight text-stone-900 ${business.isFeatured ? "group-hover:text-stone-950" : "group-hover:text-amber-700"}`}>
          {previewTitle ? (
            <span className="advertisement-preview-title">{previewTitle}</span>
          ) : (
            <>
              {business.logoImage && <img src={business.logoImage} alt={`Logomarca ${business.name}`} loading="lazy" decoding="async" className="h-7 w-7 shrink-0 rounded-full border border-stone-200 bg-white p-0.5 object-contain" />}
              <a className="min-w-0 truncate" href={businessViewUrl(business)} onClick={hasBusinessPage(business) ? undefined : (event) => { if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && event.button === 0) { event.preventDefault(); onOpenDetails(business); } }}>{business.name}</a>
            </>
          )}
          {!previewTitle && isNewAdvertiser && (
            <span className="inline-flex shrink-0 items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium leading-none text-emerald-800">
              Novo anunciante
            </span>
          )}
        </h3>
        {previewTitle && (
          <div className="advertisement-preview-identification">
            {previewShortDescription && <p className="advertisement-preview-short-description">{previewShortDescription}</p>}
            <AdvertisementPreviewSummary description={previewDescription} callToAction={previewCallToAction} />
            <p className="advertisement-preview-business-name">{business.name}</p>
          </div>
        )}

        {!preview && (
          <p className={`mt-1.5 flex-1 text-xs leading-relaxed line-clamp-2 ${business.isFeatured ? "text-stone-800" : "text-stone-500"}`}>
            {business.description}
          </p>
        )}

        <div className={`${preview ? "my-1" : "my-3"} border-t ${business.isFeatured ? "border-yellow-500/60" : "border-stone-100"}`} />

        <div className={`flex items-center justify-between gap-2 ${preview ? "mt-0 border-t-0 pt-1" : "mt-1 border-t border-stone-100 pt-2"}`}>
          <div className={`flex items-center ${preview ? "gap-0" : "gap-1"}`} aria-label={`Contato e compartilhamento de ${business.name}`}>
            {business.whatsapp && (
              <a onClick={() => trackBusinessEvent(business.slug, "whatsapp")} className={`flex ${preview ? "h-8 w-8" : "h-10 w-10"} items-center justify-center rounded-full text-stone-500 transition-colors hover:bg-emerald-50 hover:text-emerald-700 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-emerald-600`} target="_blank" rel="noopener noreferrer" title={`Conversar com ${business.name} no WhatsApp`} aria-label={`Conversar com ${business.name} no WhatsApp`} href={whatsappUrl}><img src="/assets/social/whatsapp.svg" alt="" aria-hidden="true" className="h-4 w-4" /></a>
            )}
            <a className={`flex ${preview ? "h-8 w-8" : "h-10 w-10"} items-center justify-center rounded-full text-stone-500 transition-colors hover:bg-blue-50 hover:text-blue-700 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-blue-600`} target="_blank" rel="noopener noreferrer" title={`Compartilhar ${business.name} no Facebook`} aria-label={`Compartilhar ${business.name} no Facebook`} href={`https://www.facebook.com/sharer/sharer.php?u=${encodedUrl}`}><img src="/assets/social/facebook.svg" alt="" aria-hidden="true" className="h-4 w-4" /></a>
            <button type="button" onClick={() => { void copyLink(); }} title="Copiar link do perfil" aria-label={`Copiar link de ${business.name}`} className={`flex ${preview ? "h-8 w-8" : "h-10 w-10"} items-center justify-center rounded-full text-stone-500 transition-colors hover:bg-amber-50 hover:text-amber-800 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-amber-600`}>{copied ? <BadgeCheck className="h-4 w-4" /> : <Link2 className="h-4 w-4" />}</button>
          </div>
          <a
            href={paidPageUrl || businessViewUrl(business)}
            onClick={!paidPageUrl && !hasBusinessPage(business) ? (event) => { if (!event.ctrlKey && !event.metaKey && !event.shiftKey && !event.altKey && event.button === 0) { event.preventDefault(); onOpenDetails(business); } } : undefined}
            className={`flex ${preview ? "min-h-8 px-3 py-1" : "min-h-10 px-4 py-2"} shrink-0 items-center justify-center gap-1.5 rounded-full bg-stone-900 text-xs font-semibold text-white shadow-sm transition-colors hover:bg-amber-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-stone-700`}
            aria-label={`Ver mais sobre ${business.name}`}
            title={`Ver mais sobre ${business.name}`}
            id={`business-details-btn-${business.id}`}
          >
            <span>Ver mais</span>
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
        </div>
        {shareFeedback && <p role="status" className="mt-1 text-right text-[10px] font-medium text-stone-500">{shareFeedback}</p>}
      </div>
    </div>
  );
}
