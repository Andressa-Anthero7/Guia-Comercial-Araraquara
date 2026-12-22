import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { QRCodeSVG } from "qrcode.react";
import { CheckCircle2, Printer, Ticket, X } from "lucide-react";
import { ensureCsrf, request } from "../api";
import { BrandLogo } from "./BrandLogo";
import "./coupon-voucher.css";

export interface Voucher {
  code: string; customer_name: string; whatsapp: string; title: string; description: string;
  business_name: string; business_logo: string; expires_at: string | null; created_at: string;
  redeemed_at: string | null; status: "ready" | "redeemed" | "expired" | "unavailable";
}
export const voucherStatus = { ready: "Pronto para usar", redeemed: "Resgatado", expired: "Expirado", unavailable: "Indisponível" };
export const voucherUrl = (code: string) => import.meta.env.DEV || import.meta.env.MODE === "test"
  ? `${window.location.origin}/area-do-anunciante/cupons#cupom=${code}`
  : code;
export const prettyCode = (code: string) => code.match(/.{1,4}/g)?.join("-") || code;
export function VoucherCard({ voucher, preview = false }: { voucher: Voucher; preview?: boolean }) {
  return <article className="voucher-ticket" aria-label={preview ? "Prévia do cupom individual" : "Cupom individual"}>
    <header className="voucher-brands"><div>{voucher.business_logo ? <img src={voucher.business_logo} alt={`Logomarca de ${voucher.business_name}`} onError={e => { e.currentTarget.hidden = true; }} /> : <Ticket aria-hidden="true" />}<strong>{voucher.business_name}</strong></div><BrandLogo className="voucher-guide-logo" /></header>
    <div className="voucher-offer"><span>EXCLUSIVO PARA VOCÊ</span><h3>{voucher.title}</h3><p>{voucher.description}</p></div>
    <div className="voucher-holder"><span>CLIENTE</span><strong>{voucher.customer_name}</strong><p>WhatsApp +{voucher.whatsapp}</p><small>Um cupom por WhatsApp nesta oferta. Uso único.</small></div>
    <div className="voucher-validation"><QRCodeSVG value={preview ? "https://guiacomararaquara.com.br/area-do-anunciante/cupons#demonstracao=SEM-VALOR" : voucherUrl(voucher.code)} size={184} marginSize={4} level="M" title={preview ? "QR Code ilustrativo, sem validade" : "QR Code para conferência no caixa"} /><div><span className={`voucher-status voucher-status-${voucher.status}`}>{preview ? "Prévia · sem validade" : voucherStatus[voucher.status]}</span><p>{preview ? "Código e QR individuais na emissão." : "Apresente este QR Code no caixa."}</p><code>{preview ? "EXEMPLO · SEM VALOR" : prettyCode(voucher.code)}</code><small>{voucher.expires_at ? `Válido até ${new Date(voucher.expires_at + "T12:00:00").toLocaleDateString("pt-BR")}` : "Consulte a disponibilidade da oferta na empresa."}</small></div></div>
    <footer>O estabelecimento confirma a validade e registra o uso no momento do atendimento.</footer>
  </article>;
}

export function ClaimCouponButton({ couponId, businessName, remaining }: { couponId: string; businessName: string; remaining?: number | null }) {
  const [open, setOpen] = useState(false);
  return <><button type="button" className="voucher-action" disabled={remaining === 0} onClick={() => setOpen(true)}><Ticket size={18} />{remaining === 0 ? "Cupons esgotados" : "Garantir meu cupom"}</button>{remaining != null && remaining > 0 && <small className="voucher-note">{remaining} cupom(ns) disponível(is)</small>}{open && <ClaimDialog couponId={couponId} businessName={businessName} onClose={() => setOpen(false)} />}</>;
}

function ClaimDialog({ couponId, businessName, onClose }: { couponId: string; businessName: string; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [voucher, setVoucher] = useState<Voucher | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    dialog.current?.showModal();
    document.body.classList.add("voucher-dialog-open");
    return () => { document.body.classList.remove("voucher-dialog-open"); previous?.focus(); };
  }, []);
  return createPortal(<dialog ref={dialog} className="voucher-dialog" aria-labelledby="voucher-dialog-title" onCancel={event => { event.preventDefault(); if (!busy) onClose(); }}>
    <div className="voucher-dialog-top"><div><span>GUIA COMERCIAL ARARAQUARA</span><h2 id="voucher-dialog-title">{voucher ? "Seu cupom está pronto" : "Uma oferta com seu nome"}</h2></div><button type="button" aria-label="Fechar cupom" disabled={busy} onClick={onClose}><X /></button></div>
    {voucher ? <><p className="voucher-success"><CheckCircle2 size={18} />Emitido! Salve agora para apresentar no caixa.</p><VoucherCard voucher={voucher} /><button className="voucher-action voucher-print" onClick={() => window.print()}><Printer size={18} />Imprimir / salvar PDF</button><p className="voucher-note">Guarde o PDF ou uma captura desta tela antes de fechar. Nenhuma mensagem é enviada automaticamente ao WhatsApp.</p></> : <form onSubmit={async event => {
      event.preventDefault(); if (busy) return;
      const data = new FormData(event.currentTarget); setBusy(true); setError("");
      try { await ensureCsrf(); setVoucher(await request<Voucher>(`/api/coupons/${couponId}/claim/`, { method: "POST", body: JSON.stringify({ customer_name: data.get("customer_name"), whatsapp: data.get("whatsapp"), consent: data.get("consent") === "on" }) })); }
      catch (reason) { setError(reason instanceof Error ? reason.message : "Não foi possível emitir seu cupom."); }
      finally { setBusy(false); }
    }}><p className="voucher-note">Garanta sua oferta em <strong>{businessName}</strong>. Você receberá um código individual para uso no estabelecimento.</p><fieldset disabled={busy}><label>Seu nome<input name="customer_name" autoComplete="name" minLength={3} maxLength={120} required placeholder="Como você se chama?" /></label><label>WhatsApp com DDD<input name="whatsapp" type="tel" autoComplete="tel" maxLength={30} required placeholder="(16) 99999-9999" /></label><label className="voucher-consent"><input name="consent" type="checkbox" required /><span>Autorizo o Guia e este estabelecimento a usar meu nome e WhatsApp para identificar e validar este cupom. Isso não autoriza mensagens promocionais.</span></label><p className="voucher-note">Um cupom por WhatsApp para esta oferta. O número é informado por você, sem verificação por mensagem.</p>{error && <p role="alert" className="voucher-error">{error}</p>}<button className="voucher-action" type="submit">{busy ? "Emitindo seu cupom…" : "Emitir meu cupom com QR Code"}</button></fieldset></form>}
  </dialog>, document.body);
}
