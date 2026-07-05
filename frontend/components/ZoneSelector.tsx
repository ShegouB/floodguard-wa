"use client";

import { Zone } from "@/lib/api";
import { useLanguage } from "@/lib/language-context";

export function ZoneSelector({
  zones,
  selectedId,
  onSelect,
}: {
  zones: Zone[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const { t } = useLanguage();

  // Group by country so the dropdown scales as more regions get added.
  const byCountry = zones.reduce<Record<string, Zone[]>>((acc, z) => {
    (acc[z.country] ||= []).push(z);
    return acc;
  }, {});

  return (
    <select
      value={selectedId ?? ""}
      onChange={(e) => onSelect(e.target.value)}
      style={{
        width: "100%",
        background: "var(--ink-2)",
        border: "1px solid var(--ink-3)",
        color: "var(--mist)",
        padding: "14px 16px",
        borderRadius: 10,
        fontSize: 15,
        fontFamily: "var(--font-body)",
        appearance: "none",
      }}
    >
      <option value="" disabled>
        {t.zonePlaceholder}
      </option>
      {Object.entries(byCountry).map(([country, countryZones]) => (
        <optgroup key={country} label={country}>
          {countryZones.map((z) => (
            <option key={z.id} value={z.id}>
              {z.name} — {z.commune}
            </option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}
