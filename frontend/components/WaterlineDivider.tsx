"use client";

const BAND_COLOR: Record<string, string> = {
  low: "var(--risk-low)",
  moderate: "var(--risk-moderate)",
  high: "var(--risk-high)",
  critical: "var(--risk-critical)",
};

export function WaterlineDivider({
  score,
  band,
}: {
  score: number | null;
  band: string | null;
}) {
  // Waterline height maps directly to the real risk score (0-1 -> 6%-100%).
  // This isn't decorative: the line's position IS the data.
  const heightPct = score !== null ? 6 + score * 94 : 6;
  const color = band ? BAND_COLOR[band] : "var(--lagoon)";

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        height: 3,
        background: "var(--ink-3)",
        borderRadius: 2,
        overflow: "hidden",
      }}
      aria-hidden="true"
    >
      <div
        style={{
          position: "absolute",
          left: 0,
          top: 0,
          bottom: 0,
          width: `${heightPct}%`,
          background: color,
          transition: "width 0.6s ease, background 0.4s ease",
        }}
      />
    </div>
  );
}
