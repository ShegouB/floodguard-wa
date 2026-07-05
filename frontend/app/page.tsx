"use client";

import { useEffect, useState } from "react";
import { fetchZones, fetchRiskScore, Zone, RiskScore } from "@/lib/api";
import { useLanguage } from "@/lib/language-context";
import { ZoneSelector } from "@/components/ZoneSelector";
import { RiskCard } from "@/components/RiskCard";
import { WaterlineDivider } from "@/components/WaterlineDivider";

export default function Home() {
  const { t, locale, toggleLocale } = useLanguage();

  const [zones, setZones] = useState<Zone[]>([]);
  const [zonesError, setZonesError] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [risk, setRisk] = useState<RiskScore | null>(null);
  const [loadingScore, setLoadingScore] = useState(false);
  const [scoreError, setScoreError] = useState(false);

  useEffect(() => {
    fetchZones()
      .then(setZones)
      .catch(() => setZonesError(true));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    setLoadingScore(true);
    setScoreError(false);
    setRisk(null);
    fetchRiskScore(selectedId)
      .then(setRisk)
      .catch(() => setScoreError(true))
      .finally(() => setLoadingScore(false));
  }, [selectedId]);

  return (
    <main style={{ maxWidth: 640, margin: "0 auto", padding: "36px 20px 80px" }}>
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 28 }}>
        <span style={{ fontFamily: "var(--font-display)", fontWeight: 600, fontSize: 18, color: "var(--mist)" }}>
          {t.brand}
        </span>
        <button
          onClick={toggleLocale}
          aria-label="Toggle language"
          style={{
            background: "transparent",
            border: "1px solid var(--ink-3)",
            color: "var(--mist-dim)",
            borderRadius: 20,
            padding: "6px 14px",
            fontSize: 13,
            cursor: "pointer",
            fontFamily: "var(--font-mono)",
          }}
        >
          {t.langToggle}
        </button>
      </header>

      <WaterlineDivider score={risk?.score ?? null} band={risk?.band ?? null} />

      <h1
        style={{
          fontFamily: "var(--font-display)",
          fontWeight: 600,
          fontSize: "clamp(28px, 6vw, 40px)",
          lineHeight: 1.15,
          margin: "28px 0 32px",
          color: "var(--mist)",
        }}
      >
        {t.tagline}
      </h1>

      <label
        style={{
          display: "block",
          fontSize: 13,
          color: "var(--mist-dim)",
          marginBottom: 8,
          textTransform: "uppercase",
          letterSpacing: "0.06em",
        }}
      >
        {t.zoneSelectLabel}
      </label>

      {zonesError ? (
        <ErrorNote text={t.errorLoadingZones} />
      ) : (
        <ZoneSelector zones={zones} selectedId={selectedId} onSelect={setSelectedId} />
      )}

      <div style={{ marginTop: 24 }}>
        {loadingScore && <LoadingNote text={t.loading} />}
        {scoreError && <ErrorNote text={t.errorLoadingScore} />}
        {risk && !loadingScore && <RiskCard data={risk} />}
      </div>

      <footer style={{ marginTop: 56, fontSize: 12, color: "var(--mist-dim)", lineHeight: 1.6 }}>
        {t.footerSource}
      </footer>
    </main>
  );
}

function LoadingNote({ text }: { text: string }) {
  return <p style={{ color: "var(--mist-dim)", fontSize: 14 }}>{text}</p>;
}

function ErrorNote({ text }: { text: string }) {
  return (
    <p
      style={{
        color: "var(--laterite)",
        fontSize: 14,
        background: "var(--ink-2)",
        border: "1px solid var(--ink-3)",
        borderRadius: 8,
        padding: "12px 14px",
      }}
    >
      {text}
    </p>
  );
}
