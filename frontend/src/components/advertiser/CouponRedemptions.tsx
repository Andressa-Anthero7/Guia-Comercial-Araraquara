import { useEffect, useRef, useState } from "react";
import { Camera, Search, CheckCircle2 } from "lucide-react";
import { ensureCsrf, request } from "../../api";
import { Voucher, VoucherCard, prettyCode, voucherStatus } from "../CouponVoucher";

function scannedCode(value: string) {
  const match = value.match(/[#&]cupom=([A-Fa-f0-9]{20})(?:&|$)/);
  const code = (match?.[1] || value).replace(/[\s-]/g, "").toUpperCase();
  return /^[A-F0-9]{20}$/.test(code) ? code : "";
}

function Scanner({ onCode, onClose }: { onCode: (code: string) => void; onClose: () => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let cancelled = false;
    let stop: (() => void) | undefined;
    const element = video.current;
    void (async () => {
      try {
        const { BrowserQRCodeReader } = await import("@zxing/browser");
        if (cancelled || !element) return;
        const controls = await new BrowserQRCodeReader().decodeFromConstraints({ video: { facingMode: { ideal: "environment" } }, audio: false }, element, (result, _, controls) => {
          if (!result || cancelled) return;
          const code = scannedCode(result.getText());
          if (!code) { setError("Este QR Code não é um cupom do Guia."); return; }
          controls.stop(); onCode(code);
        });
        stop = () => controls.stop();
        if (cancelled) controls.stop();
      } catch { if (!cancelled) setError("Não foi possível abrir a câmera. Autorize o acesso ou digite o código abaixo."); }
    })();
    return () => { cancelled = true; stop?.(); (element?.srcObject as MediaStream | null)?.getTracks().forEach(track => track.stop()); };
  }, []);
  return <div className="voucher-camera"><video ref={video} muted playsInline aria-label="Leitor de QR Code" />{error && <p role="alert" className="voucher-error">{error}</p>}<button className="workspace-secondary" type="button" onClick={onClose}>Fechar câmera</button></div>;
}

export function CouponRedemptions({ onRedeemed }: { onRedeemed?: () => void }) {
  const initialCode = scannedCode(location.hash);
  const [query, setQuery] = useState(initialCode);
  const [vouchers, setVouchers] = useState<Voucher[]>([]);
  const [selected, setSelected] = useState<Voucher | null>(null);
  const [scanning, setScanning] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const sequence = useRef(0);
  const redeemLock = useRef(false);
  async function search(value: string) {
    const id = ++sequence.current;
    setLoading(true); setError(""); setNotice(""); setSelected(null);
    try {
      const data = await request<{ results: Voucher[] }>(`/api/advertiser/vouchers/?q=${encodeURIComponent(value)}`);
      if (id !== sequence.current) return;
      setVouchers(data.results);
      if (scannedCode(value)) setSelected(data.results.find(v => v.code === scannedCode(value)) || null);
    } catch (reason) { if (id === sequence.current) { setVouchers([]); setError(reason instanceof Error ? reason.message : "Falha na consulta."); } }
    finally { if (id === sequence.current) setLoading(false); }
  }
  useEffect(() => { void search(initialCode); return () => { sequence.current++; }; }, []);
  return <section className="voucher-desk" aria-label="Resgate no caixa"><h3>Resgate no caixa</h3><p className="voucher-note">Leia o QR Code ou busque pelo código, nome ou WhatsApp. Confira o cliente e as condições antes de confirmar.</p>
    {scanning && <Scanner onClose={() => setScanning(false)} onCode={code => { setScanning(false); setQuery(code); void search(code); }} />}
    <form onSubmit={event => { event.preventDefault(); void search(scannedCode(query) || query); }}><label>Localizar cupom<input value={query} onChange={event => setQuery(event.target.value)} placeholder="Código, nome ou WhatsApp" disabled={busy} /></label><button className="voucher-action" disabled={busy || loading}><Search size={16} />Consultar</button><button type="button" className="workspace-secondary" disabled={busy || scanning} onClick={() => setScanning(true)}><Camera size={17} />Ler QR Code</button></form>
    {error && <p role="alert" className="voucher-error">{error}</p>}{notice && <p role="status" className="voucher-success"><CheckCircle2 size={18} />{notice}</p>}
    {loading ? <p role="status">Consultando cupons…</p> : <><p className="voucher-note">{vouchers.length ? `${vouchers.length} cupom(ns) na consulta · até 100 registros mais recentes` : !error ? "Nenhum cupom emitido encontrado nesta consulta." : ""}</p><div className="voucher-results">{vouchers.map(v => <button type="button" className="voucher-result" key={v.code} disabled={busy} onClick={() => { setSelected(v); setNotice(""); setError(""); }}><span><strong>{v.customer_name}</strong><small>{v.business_name} · {v.title}</small><small>{prettyCode(v.code)}</small></span><span className={`voucher-status voucher-status-${v.status}`}>{voucherStatus[v.status]}</span></button>)}</div></>}
    {selected && <div className="voucher-selected"><VoucherCard voucher={selected} />{selected.redeemed_at && <p className="voucher-note">Resgate registrado em {new Date(selected.redeemed_at).toLocaleString("pt-BR", { timeZone: "America/Sao_Paulo" })}.</p>}{selected.status === "ready" && <button type="button" className="voucher-action" disabled={busy || loading} onClick={async () => {
      if (redeemLock.current) return;
      if (!window.confirm(`Confirmar o uso do cupom de ${selected.customer_name} em ${selected.business_name}? Esta confirmação encerra o cupom.`)) return;
      redeemLock.current = true; setBusy(true); setError(""); setNotice("");
      try {
        await ensureCsrf(); const updated = await request<Voucher>("/api/advertiser/vouchers/", { method: "POST", body: JSON.stringify({ code: selected.code, confirm: true }) });
        onRedeemed?.(); setSelected(updated); setVouchers(current => current.map(v => v.code === updated.code ? updated : v)); setNotice("Resgate confirmado. Este cupom não pode ser usado novamente.");
      } catch (reason) { setError(reason instanceof Error ? reason.message : "Falha ao confirmar. Consulte novamente antes de tentar."); }
      finally { redeemLock.current = false; setBusy(false); }
    }}>{busy ? "Confirmando resgate…" : "Confirmar resgate no caixa"}</button>}</div>}
  </section>;
}
