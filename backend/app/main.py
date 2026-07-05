"""
FloodGuard WA — Phase 1 backend

Endpoints:
  GET /api/zones            -> list all known zones with their static risk data
  GET /api/risk-score/{id}  -> compute a live risk score for one zone, using
                                 real rainfall data fetched from Open-Meteo
                                 (forecast + past 14 days, in a single call)

Still placeholder: only for zones where the pipeline hasn't computed
distance_to_water_m yet — falls back to a neutral 200m rather than a fixed
wrong value. Run the pipeline script to fill this in for real per zone.

Run locally:
    pip install fastapi uvicorn requests
    uvicorn app.main:app --reload
"""

import json
from pathlib import Path

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="FloodGuard WA API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten before production
    allow_methods=["*"],
    allow_headers=["*"],
)

REGIONS_DIR = Path(__file__).parent.parent.parent / "data" / "regions"
ENRICHED_DIR = Path(__file__).parent.parent.parent / "data" / "enriched"


def load_zones():
    """
    Merges zones from every region file. For each region, prefers the
    enriched version (real coordinates/elevation/distance from the pipeline)
    and falls back to the seed version if the pipeline hasn't been run yet
    for that region. Each zone carries its region_id and country so the
    frontend can group them.
    """
    all_zones = []
    if not REGIONS_DIR.exists():
        return all_zones

    for region_file in sorted(REGIONS_DIR.glob("*.json")):
        enriched_file = ENRICHED_DIR / region_file.name
        source_path = enriched_file if enriched_file.exists() else region_file
        with open(source_path, encoding="utf-8") as f:
            region = json.load(f)
        for zone in region["zones"]:
            zone["region_id"] = region["region_id"]
            zone["country"] = region["country"]
            all_zones.append(zone)
    return all_zones


# --- Risk formula ---
# Rainfall (combined), water proximity, and elevation weights are grounded in
# Houessinon et al. 2022's AHP analysis (rainfall ~36%, water proximity 21%,
# elevation 4%). The historical_vulnerability weight is NOT from that study —
# it was originally set to 0.39 just to make everything sum to 1.0, and that
# was a mistake: it made a static yes/no flag the single biggest driver of
# the score (57% of one real test case), drowning out the live rainfall
# signal that's supposed to make this a *predictive* tool. Rebalanced below
# so rainfall carries proportionately more weight, since that's the one
# thing in this formula that changes day to day.
WEIGHTS = {
    "forecast_rainfall": 0.32,
    "accumulated_rainfall": 0.24,
    "elevation": 0.04,
    "water_proximity": 0.21,
    "historical_vulnerability": 0.19,
}

RISK_BAND_SCORE = {"low": 0.15, "moderate": 0.45, "high": 0.80}

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def fetch_rainfall(lat: float, lon: float) -> dict:
    """
    Single Open-Meteo call returns both:
      - forecast rainfall: sum of next 3 days' precipitation (via forecast_days=3)
      - accumulated rainfall: sum of past 14 days' precipitation (via past_days=14)
    This is the real replacement for the old circular placeholder that derived
    fake rainfall from the risk band itself.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "precipitation_sum",
        "past_days": 14,
        "forecast_days": 3,
        "timezone": "Africa/Porto-Novo",
    }
    resp = requests.get(OPEN_METEO_FORECAST_URL, params=params, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    daily = data["daily"]
    dates = daily["time"]
    precip = daily["precipitation_sum"]

    # past_days=14 + forecast_days=3 returns 17 days total; the last 3 are the forecast window
    accumulated_mm = sum(v for v in precip[:-3] if v is not None)
    forecast_mm = sum(v for v in precip[-3:] if v is not None)

    return {
        "forecast_rainfall_mm": round(forecast_mm, 1),
        "accumulated_rainfall_mm": round(accumulated_mm, 1),
        "dates_used": dates,
        "daily_precipitation_mm": precip,
    }


def normalize(value: float, max_value: float) -> float:
    return max(0.0, min(1.0, value / max_value))


def compute_score(
    forecast_rainfall_mm: float,
    accumulated_rainfall_mm: float,
    elevation_m: float,
    distance_to_water_m: float,
    historical_flag: bool,
) -> dict:
    factors = {
        "forecast_rainfall": normalize(forecast_rainfall_mm, 150),
        "accumulated_rainfall": normalize(accumulated_rainfall_mm, 300),
        "elevation": 1 - normalize(elevation_m, 70),
        # Ceiling recalibrated from an arbitrary 400m guess to 2000m, based on
        # real distance-to-water data across all 17 zones: High/Moderate risk
        # zones overlap heavily between 85-850m, while Low-risk zones only
        # start around 1900m+. 400m was putting real coastal High-risk zones
        # (e.g. 1er Arrondissement at 818m) at zero water-proximity risk,
        # which contradicts both the study and the live flooding happening there.
        "water_proximity": 1 - normalize(distance_to_water_m, 2000),
        "historical_vulnerability": 1.0 if historical_flag else 0.0,
    }
    score = sum(factors[k] * WEIGHTS[k] for k in factors)
    if score < 0.25:
        band = "low"
    elif score < 0.5:
        band = "moderate"
    elif score < 0.75:
        band = "high"
    else:
        band = "critical"
    return {"score": round(score, 3), "band": band, "factor_breakdown": factors}


class RiskScoreResponse(BaseModel):
    zone_id: str
    zone_name: str
    score: float
    band: str
    factor_breakdown: dict
    inputs_debug: dict


@app.get("/api/zones")
def list_zones():
    return load_zones()


@app.get("/api/risk-score/{zone_id}", response_model=RiskScoreResponse)
def risk_score(zone_id: str):
    zones = load_zones()
    zone = next((z for z in zones if z["id"] == zone_id), None)
    if zone is None:
        raise HTTPException(status_code=404, detail="Zone not found")

    if zone.get("lat") is None or zone.get("lon") is None:
        raise HTTPException(
            status_code=422,
            detail=f"Zone '{zone_id}' has no coordinates yet — run the data pipeline first.",
        )

    try:
        rainfall = fetch_rainfall(zone["lat"], zone["lon"])
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not reach Open-Meteo for live rainfall data: {exc}",
        )

    # historical_flag still a simplification — see README for what's still placeholder
    historical_flag = zone["risk_band"] in ("high", "moderate")

    distance_to_water_m = zone.get("distance_to_water_m")
    if distance_to_water_m is None:
        # Pipeline hasn't computed this yet for this zone — fall back to a
        # neutral mid-range value rather than silently pretending it's 0m or 400m.
        distance_to_water_m = 200

    result = compute_score(
        forecast_rainfall_mm=rainfall["forecast_rainfall_mm"],
        accumulated_rainfall_mm=rainfall["accumulated_rainfall_mm"],
        elevation_m=zone.get("elevation_m") or 25,
        distance_to_water_m=distance_to_water_m,
        historical_flag=historical_flag,
    )

    return {
        "zone_id": zone["id"],
        "zone_name": zone["name"],
        **result,
        "inputs_debug": {
            "forecast_rainfall_mm": rainfall["forecast_rainfall_mm"],
            "accumulated_rainfall_mm": rainfall["accumulated_rainfall_mm"],
            "elevation_m": zone.get("elevation_m"),
            "distance_to_water_m": zone.get("distance_to_water_m"),
            "distance_to_water_is_placeholder": zone.get("distance_to_water_m") is None,
        },
    }
