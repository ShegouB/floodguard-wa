"use client";

import { RiskScore } from "@/lib/api";
import { useLanguage } from "@/lib/language-context";
import { WaterlineDivider } from "./WaterlineDivider";

const BAND_COLOR: Record<string, string> = {
  low: "var(--risk-low)",
  moderate: "var(--risk-moderate)",
  high: "var(--risk-high)",
  critical: "var(--risk-critical)",
};

export function RiskCard({ data }: { data: RiskScore }) {
  const { t } = useLanguage();
  const color = BAND_COLOR[data.band];

  return (
    <div
      style={{
        background: "var(--ink-2)",
        border: "1px solid var(--ink-3)",
        borderRadius: 16,
        padding: "28px 28px 32px",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 6 }}>
        <span style={{ fontFamily: "var(--font-body)", fontSize: 13, color: "var(--mist-dim)", textTransform: "uppercase", letterSpacing: "0.06em" }}>
          {data.zone_name}
        </span>
        <span style={{ fontFamily: "var(--font-mono)", fontSize: 12, color: "var(--mist-dim)" }}>
          {t.scoreLabel}: {data.score.toFixed(2)}
        </span>
      </div>

      <div
        style={{
          fontFamily: "var(--font-display)",
          fontWeight: 600,
          fontSize: 40,
          color,
          marginBottom: 16,
          lineHeight: 1,
        }}
      >
        {t.band[data.band]}
      </div>

      <WaterlineDivider score={data.score} band={data.band} />

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, marginTop: 24 }}>
        <DataPoint label={t.forecastLabel} value={`${data.inputs_debug.forecast_rainfall_mm} mm`} />
        <DataPoint label={t.accumulatedLabel} value={`${data.inputs_debug.accumulated_rainfall_mm} mm`} />
        <DataPoint
          label={t.elevationLabel}
          value={data.inputs_debug.elevation_m !== null ? `${data.inputs_debug.elevation_m} m` : "—"}
        />
        <DataPoint
          label={t.distanceLabel}
          value={data.inputs_debug.distance_to_water_m !== null ? `${data.inputs_debug.distance_to_water_m} m` : "—"}
        />
      </div>

      <div
        style={{
          marginTop: 24,
          background: "var(--ink-3)",
          borderRadius: 10,
          padding: "14px 16px",
          fontSize: 14.5,
          lineHeight: 1.55,
          color: "var(--mist)",
        }}
      >
        {t.action[data.band]}
      </div>
    </div>
  );
}

function DataPoint({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div style={{ fontSize: 11.5, color: "var(--mist-dim)", marginBottom: 3 }}>{label}</div>
      <div style={{ fontFamily: "var(--font-mono)", fontSize: 15, color: "var(--mist)" }}>{value}</div>
    </div>
  );
}
