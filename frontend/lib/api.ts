const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type Zone = {
  id: string;
  name: string;
  commune: string;
  risk_band: "low" | "moderate" | "high";
  lat: number | null;
  lon: number | null;
  elevation_m: number | null;
  distance_to_water_m: number | null;
  region_id: string;
  country: string;
};

export type RiskScore = {
  zone_id: string;
  zone_name: string;
  score: number;
  band: "low" | "moderate" | "high" | "critical";
  factor_breakdown: Record<string, number>;
  inputs_debug: {
    forecast_rainfall_mm: number;
    accumulated_rainfall_mm: number;
    elevation_m: number | null;
    distance_to_water_m: number | null;
    distance_to_water_is_placeholder: boolean;
  };
};

export async function fetchZones(): Promise<Zone[]> {
  const res = await fetch(`${API_URL}/api/zones`);
  if (!res.ok) throw new Error(`Failed to fetch zones: ${res.status}`);
  return res.json();
}

export async function fetchRiskScore(zoneId: string): Promise<RiskScore> {
  const res = await fetch(`${API_URL}/api/risk-score/${zoneId}`);
  if (!res.ok) throw new Error(`Failed to fetch risk score: ${res.status}`);
  return res.json();
}
