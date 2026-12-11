export function AdvertisementPreviewSummary({ description = "", callToAction = "" }: {
  description?: string;
  callToAction?: string;
}) {
  const text = description.trim().replace(/\s+/g, " ");
  if (!text) return null;

  const characters = Array.from(text);
  const prefix = characters.slice(0, 60).join("");
  const excerpt = characters.length > 60 && characters[60] !== " "
    ? prefix.replace(/\s+\S*$/, "") || prefix
    : prefix.trimEnd();
  const cta = callToAction.trim();

  return (
    <span className="advertisement-preview-summary">
      <span className="advertisement-preview-summary-description">{excerpt}</span>
      <span>.....</span>
      {cta && <strong className="advertisement-preview-summary-cta">{cta}</strong>}
    </span>
  );
}
