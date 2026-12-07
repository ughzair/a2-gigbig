import type { Evidence } from "./types";

const CITE = /\[([\w\-]+(?:\s*[,;]\s*[\w\-]+)*)\]/g;

/** Renders a letter; every cited claim shows its evidence on hover or keyboard focus. */
export default function EvidenceHover({ text, evidence }: { text: string; evidence: Evidence[] }) {
  const byId = new Map(evidence.map((e) => [e.id, e]));
  const parts = text.split(CITE);
  return (
    <p className="letter">
      {parts.map((part, i) => {
        if (i % 2 === 0) return <span key={i}>{part}</span>;
        return part.split(/[,;]\s*/).map((id, n) => {
          const item = byId.get(id);
          return (
            <span key={`${i}-${n}`} className="cite" tabIndex={0} aria-describedby={`tip-${i}-${n}`}>
              [{n + 1 + Math.floor(i / 2)}]
              <span role="tooltip" id={`tip-${i}-${n}`} className="tip">
                <strong>{item?.title ?? id}</strong>
                <br />
                {item ? item.text.slice(0, 260) : "Evidence not found."}
              </span>
            </span>
          );
        });
      })}
    </p>
  );
}
