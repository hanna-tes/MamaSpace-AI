import { useId } from "react";

/**
 * A woven border inspired by tibeb, the hand-woven band on a netela or habesha kemis.
 * Pure SVG pattern: weighs nothing and scales to any width.
 */
export function Tibeb({ className = "", height = 14 }: { className?: string; height?: number }) {
  const id = useId().replace(/:/g, "");
  return (
    <svg
      aria-hidden="true"
      className={className}
      width="100%"
      height={height}
      style={{ display: "block" }}
    >
      <defs>
        <pattern id={`t${id}`} width="28" height="14" patternUnits="userSpaceOnUse">
          <rect width="28" height="14" fill="var(--color-jade)" />
          <rect y="0" width="28" height="2" fill="var(--color-adey)" />
          <rect y="12" width="28" height="2" fill="var(--color-adey)" />
          {/* diamond */}
          <path d="M14 3 L20 7 L14 11 L8 7 Z" fill="var(--color-berry)" />
          <path d="M14 5.4 L16.6 7 L14 8.6 L11.4 7 Z" fill="var(--color-netela)" />
          {/* side crosses */}
          <path d="M0 6h3v2H0zM25 6h3v2h-3z" fill="var(--color-adey)" />
          <path d="M1 5h1v4H1zM26 5h1v4h-1z" fill="var(--color-adey)" />
        </pattern>
      </defs>
      <rect width="100%" height={height} fill={`url(#t${id})`} />
    </svg>
  );
}

/** Small Adey Abeba flower, the MamaSpeace mark. */
export function AdeyMark({ size = 28, className = "" }: { size?: number; className?: string }) {
  const petals = Array.from({ length: 10 }, (_, i) => i * 36);
  return (
    <svg aria-hidden="true" width={size} height={size} viewBox="0 0 40 40" className={className}>
      {petals.map((deg) => (
        <ellipse key={deg} cx="20" cy="9.5" rx="3.4" ry="8" fill="var(--color-adey)" transform={`rotate(${deg} 20 20)`} />
      ))}
      <circle cx="20" cy="20" r="5.5" fill="var(--color-jade-deep)" />
      <circle cx="20" cy="20" r="2.2" fill="var(--color-adey-mist)" />
    </svg>
  );
}
