import { useState } from "react";
import { Event } from "../types";
import { ArrowUpRight, Bookmark, Calendar, Image as ImageIcon, MapPin, Ticket } from "lucide-react";

interface EventSectionProps {
  events: Event[];
}

function EventImages({ event, featured, compact }: { event: Event; featured: boolean; compact: boolean }) {
  const [failedImages, setFailedImages] = useState<string[]>([]);
  const [activeImage, setActiveImage] = useState("");
  const images = [...new Set([event.image, ...(event.images ?? [])].filter(Boolean))]
    .filter((image) => !failedImages.includes(image));
  const selectedImage = images.includes(activeImage) ? activeImage : images[0];
  const rejectImage = (image: string) => setFailedImages((previous) => [...previous, image]);

  return (
    <div className={`flex min-w-0 flex-col bg-stone-950 ${compact ? "h-full" : ""}`}>
      <div
        className={`group relative isolate flex items-center justify-center overflow-hidden ${featured ? "min-h-[320px] flex-1 lg:min-h-[440px]" : compact ? "h-[170px] flex-1 md:h-full md:min-h-[220px]" : "h-[150px] sm:h-[168px]"}`}
        data-event-cover
      >
        {selectedImage ? (
          <>
            <img
              src={selectedImage}
              alt=""
              aria-hidden="true"
              className="absolute inset-0 h-full w-full scale-110 object-cover opacity-40 blur-2xl"
              referrerPolicy="no-referrer"
              onError={() => rejectImage(selectedImage)}
            />
            <div className="absolute inset-0 bg-slate-950/30" aria-hidden="true" />
            <img
              src={selectedImage}
              alt={event.title}
              className="relative z-10 h-full max-h-[500px] w-full object-contain p-4 sm:p-6"
              referrerPolicy="no-referrer"
              onError={() => rejectImage(selectedImage)}
            />
          </>
        ) : (
          <div className="flex flex-col items-center gap-3 px-6 py-12 text-center text-white/65">
            <span className="grid h-14 w-14 place-items-center rounded-2xl border border-white/15 bg-white/10">
              <ImageIcon className="h-7 w-7" aria-hidden="true" />
            </span>
            <span className="text-sm font-semibold">Imagem do evento</span>
          </div>
        )}
      </div>
      {images.length > 1 && (
        <div className={`flex overflow-x-auto border-t border-white/10 bg-slate-950/90 ${featured ? "gap-2 p-3 sm:p-4" : "gap-1 p-1.5"}`} aria-label={`Imagens de ${event.title}`}>
          {images.map((image, index) => (
            <button
              key={image}
              type="button"
              aria-label={`Ver imagem ${index + 1} de ${event.title}`}
              aria-pressed={selectedImage === image}
              onClick={() => setActiveImage(image)}
              className={`shrink-0 overflow-hidden border-2 transition ${featured ? "h-14 w-20 rounded-lg sm:h-16 sm:w-24" : compact ? "h-9 w-12 rounded-md" : "h-9 w-12 rounded-md"} ${selectedImage === image ? "border-amber-400" : "border-transparent opacity-70 hover:opacity-100"}`}
            >
              <img
                src={image}
                alt=""
                loading="lazy"
                referrerPolicy="no-referrer"
                onError={() => rejectImage(image)}
                className="h-full w-full object-cover"
              />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function EventSection({ events }: EventSectionProps) {
  const [savedEvents, setSavedEvents] = useState<string[]>(() => {
    try {
      const saved: unknown = JSON.parse(localStorage.getItem("gca_saved_events") || "[]");
      return Array.isArray(saved) ? saved.filter((id): id is string => typeof id === "string") : [];
    } catch {
      return [];
    }
  });
  const [saveError, setSaveError] = useState("");

  const toggleSaved = (eventId: string) => {
    const next = savedEvents.includes(eventId)
      ? savedEvents.filter((id) => id !== eventId)
      : [...savedEvents, eventId];
    try {
      localStorage.setItem("gca_saved_events", JSON.stringify(next));
      setSavedEvents(next);
      setSaveError("");
    } catch {
      setSaveError("N\u00e3o foi poss\u00edvel salvar neste navegador. Verifique se o armazenamento est\u00e1 permitido e tente novamente.");
    }
  };

  return (
    <section id="eventos" className="bg-[#f7f7f3] pb-12 pt-5 sm:pb-16 sm:pt-6">
      <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
        <header className="mb-5 flex flex-col gap-2 border-b border-stone-200/80 pb-3 sm:mb-7 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 id="events-title" tabIndex={-1} className="outline-none font-display text-xl font-bold tracking-tight text-stone-900 sm:text-2xl">
              Eventos e feiras em Araraquara
            </h1>
          </div>
          <span className="inline-flex w-fit shrink-0 items-center gap-1.5 rounded-full border border-stone-200 bg-white px-3 py-1.5 text-[11px] font-semibold text-stone-600 shadow-sm">
            <Calendar className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />
            {events.length} {events.length === 1 ? "evento na agenda" : "eventos na agenda"}
          </span>
        </header>

        <div id="events-list" className="scroll-mt-8">
          {saveError && <p role="alert" className="mb-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">{saveError}</p>}

          {events.length === 0 ? (
            <div className="mx-auto flex max-w-3xl flex-col items-center rounded-[28px] border border-dashed border-stone-300 bg-white px-6 py-14 text-center shadow-sm sm:px-10">
              <span className="grid h-16 w-16 place-items-center rounded-2xl bg-amber-50 text-amber-700">
                <Calendar className="h-8 w-8" aria-hidden="true" />
              </span>
              <h3 className="mt-5 font-display text-xl font-bold text-stone-900">Ainda n&#227;o h&#225; eventos publicados</h3>
              <p className="mt-2 max-w-md text-sm leading-6 text-stone-500">
                Estamos preparando a pr&#243;xima programa&#231;&#227;o. Volte em breve para descobrir os eventos da cidade.
              </p>
            </div>
          ) : (
            <div className={events.length === 1 ? "grid grid-cols-1 gap-7" : "grid grid-cols-1 gap-4"}>
              {events.map((event) => {
                const saved = savedEvents.includes(event.id);
                const featured = events.length === 1;
                return (
                  <article
                    key={event.id}
                    id={`event-card-${event.id}`}
                    className={`group overflow-hidden rounded-2xl border border-stone-200/90 bg-white shadow-[0_8px_30px_-20px_rgba(28,35,30,0.25)] transition duration-300 hover:-translate-y-0.5 hover:shadow-[0_22px_50px_-28px_rgba(28,35,30,0.35)] ${featured ? "grid grid-cols-1 lg:grid-cols-2" : "grid grid-cols-1 md:grid-cols-[minmax(220px,0.38fr)_minmax(0,1fr)]"}`}
                  >
                    <EventImages event={event} featured={featured} compact={!featured} />
                    <div className={`flex min-w-0 flex-col ${featured ? "p-5 sm:p-7 lg:p-9" : "flex-1 p-3 sm:p-4"}`}>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className={`inline-flex items-center gap-1.5 rounded-full bg-amber-50 font-bold text-amber-800 ring-1 ring-inset ring-amber-200 ${featured ? "px-3 py-1.5 text-xs" : "px-2.5 py-1 text-[11px]"}`}>
                          <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                          {event.date || "Data a confirmar"}
                        </span>
                        {event.images && event.images.length > 0 && (
                          <span className={`inline-flex items-center gap-1.5 rounded-full bg-stone-100 font-semibold text-stone-600 ${featured ? "px-3 py-1.5 text-xs" : "px-2.5 py-1 text-[11px]"}`}>
                            <ImageIcon className="h-3.5 w-3.5" aria-hidden="true" />
                            {event.images.length + (event.image ? 1 : 0)} fotos
                          </span>
                        )}
                      </div>

                      <h3 className={`font-display font-bold leading-tight tracking-tight text-stone-900 ${featured ? "mt-4 text-2xl sm:text-3xl lg:text-4xl" : "mt-3 text-base"}`}>
                        {event.title}
                      </h3>
                      {event.description && (
                        <p className={`mt-2 text-sm leading-6 text-stone-600 ${featured ? "sm:text-base sm:leading-7" : "line-clamp-2 text-xs leading-5"}`}>
                          {event.description}
                        </p>
                      )}

                      <div className={`rounded-xl bg-stone-50 ${featured ? "mt-5 p-4 sm:rounded-2xl sm:p-5" : "mt-3 p-2.5"}`}>
                        <div className="flex items-start gap-3">
                          <span className={`mt-0.5 grid shrink-0 place-items-center rounded-lg bg-white text-amber-700 shadow-sm ring-1 ring-stone-200/70 ${featured ? "h-9 w-9 rounded-xl" : "h-7 w-7"}`}>
                            <MapPin className="h-4 w-4" aria-hidden="true" />
                          </span>
                          <div className="min-w-0">
                            <p className="text-[10px] font-extrabold uppercase tracking-[0.14em] text-stone-400">Local do evento</p>
                            <p className="mt-1 text-sm font-bold text-stone-800">{event.location || "Local a confirmar"}</p>
                            {event.address && <p className="mt-1 text-xs leading-5 text-stone-500">{event.address}</p>}
                          </div>
                        </div>
                      </div>

                      <div className={`mt-auto flex flex-wrap items-center gap-2.5 ${featured ? "pt-6" : "pt-3"}`}>
                        {event.actionUrl && (
                          <a
                            href={event.actionUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className={`inline-flex items-center justify-center gap-2 rounded-xl bg-amber-400 font-bold text-stone-950 transition hover:bg-amber-300 ${featured ? "min-h-11 px-4 py-3 text-sm" : "min-h-9 px-3 py-2 text-xs"}`}
                            aria-label={`${event.actionLabel || "Comprar ou reservar"} - ${event.title}`}
                          >
                            <Ticket className="h-4 w-4" aria-hidden="true" />
                            {event.actionLabel || "Comprar ou reservar"}
                            <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={() => toggleSaved(event.id)}
                          aria-pressed={saved}
                          className={`inline-flex items-center justify-center gap-2 rounded-xl border font-bold transition ${featured ? "min-h-11 px-4 py-3 text-sm" : "min-h-9 px-3 py-2 text-xs"} ${saved ? "border-rose-200 bg-rose-50 text-rose-700" : "border-stone-200 bg-white text-stone-700 hover:border-stone-300 hover:bg-stone-50"}`}
                          id={`event-interest-btn-${event.id}`}
                        >
                          <Bookmark className={`h-4 w-4 ${saved ? "fill-rose-500 text-rose-500" : ""}`} aria-hidden="true" />
                          {saved ? "Evento salvo" : "Salvar evento"}
                        </button>
                      </div>
                      {featured && <p className="mt-3 text-[11px] text-stone-400">
                        {saved ? "Salvo neste navegador para consultar depois." : "Guarde este evento para encontrar com facilidade."}
                      </p>}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
