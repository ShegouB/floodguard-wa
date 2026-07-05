"""
FloodGuard WA — Zone data enrichment pipeline (v3, multi-region)

WHY THIS VERSION EXISTS:
v1 used Nominatim free-text search, which failed silently for numbered
arrondissements (identical wrong coordinates for 6 zones).
v2 fixed that with Overpass boundary matching, but was hardcoded to a single
country's bounding box (Grand Nokoué, Benin).
v3 generalizes to multiple regions: every JSON file in data/regions/ is its
own country/city with its own bounding box, citation, and zone list. Adding
a new country means adding a new file there — not editing this script.

Each region is still enriched independently: real OSM boundary matching,
Nominatim fallback, batch elevation, and per-zone distance-to-water via
Overpass, exactly as validated for Benin. Output goes to
data/enriched/<region_id>.json, one file per region.

Run locally:
    pip install requests
    python geocode_and_elevation.py
"""

import json
import re
import time
import unicodedata
from pathlib import Path

import requests

REGIONS_DIR = Path(__file__).parent.parent / "data" / "regions"
ENRICHED_DIR = Path(__file__).parent.parent / "data" / "enriched"
ENRICHED_DIR.mkdir(exist_ok=True)

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"

HEADERS = {"User-Agent": "FloodGuardWA-DataPipeline/0.3 (contact: djagouboris@gmail.com)"}


def normalize(name: str) -> str:
    """Strip accents, lowercase, collapse whitespace — for fuzzy name matching."""
    nfkd = unicodedata.normalize("NFKD", name)
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", ascii_str.lower()).strip()


def extract_leading_number(name: str):
    """'9e Arrondissement' -> '9'. Returns None if no leading number found."""
    match = re.match(r"^(\d+)", name)
    return match.group(1) if match else None


def fetch_overpass_boundaries(bbox: str) -> list:
    query = f"""
    [out:json][timeout:60][bbox:{bbox}];
    relation["boundary"="administrative"]["name"];
    out center tags;
    """
    resp = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=70)
    resp.raise_for_status()
    elements = resp.json().get("elements", [])
    boundaries = []
    for el in elements:
        name = el.get("tags", {}).get("name")
        center = el.get("center")
        if name and center:
            boundaries.append({"name": name, "lat": center["lat"], "lon": center["lon"]})
    return boundaries


def match_zone_to_boundary(zone_name: str, boundaries: list):
    zone_norm = normalize(zone_name)
    zone_num = extract_leading_number(zone_name)

    # Pass 1: exact normalized match
    for b in boundaries:
        if normalize(b["name"]) == zone_norm:
            return b

    # Pass 2: for numbered arrondissements, match by number + "arrondissement" in name
    if zone_num:
        for b in boundaries:
            b_norm = normalize(b["name"])
            if "arrondissement" in b_norm:
                b_num = extract_leading_number(b["name"])
                if b_num == zone_num:
                    return b

    # Pass 3: substring match for named localities/communes
    for b in boundaries:
        b_norm = normalize(b["name"])
        if zone_norm in b_norm or b_norm in zone_norm:
            return b

    return None


def geocode_nominatim(name: str, commune: str, country: str):
    query = f"{name}, {commune}, {country}"
    params = {"q": query, "format": "json", "limit": 1}
    resp = requests.get(NOMINATIM_URL, params=params, headers=HEADERS, timeout=10)
    resp.raise_for_status()
    results = resp.json()
    if not results:
        return None
    return float(results[0]["lat"]), float(results[0]["lon"])


def fetch_elevations_batch(coords: list) -> list:
    lats = ",".join(str(lat) for lat, _ in coords)
    lons = ",".join(str(lon) for _, lon in coords)
    resp = requests.get(ELEVATION_URL, params={"latitude": lats, "longitude": lons}, timeout=10)
    resp.raise_for_status()
    return resp.json()["elevation"]


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    import math
    R = 6371000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def fetch_distance_to_water(lat: float, lon: float, max_retries: int = 4) -> float:
    """Retries with backoff on 429 — the public Overpass instance rate-limits under load."""
    for radius in (500, 1000, 2500, 5000, 10000):
        query = f"""
        [out:json][timeout:30];
        (
          way["natural"="water"](around:{radius},{lat},{lon});
          way["waterway"](around:{radius},{lat},{lon});
          way["natural"="coastline"](around:{radius},{lat},{lon});
          relation["natural"="water"](around:{radius},{lat},{lon});
        );
        out geom;
        """
        for attempt in range(max_retries):
            try:
                resp = requests.post(OVERPASS_URL, data={"data": query}, headers=HEADERS, timeout=35)
                if resp.status_code == 429:
                    wait = 15 * (attempt + 1)
                    print(f"    ... rate limited by Overpass (429), waiting {wait}s before retry")
                    time.sleep(wait)
                    continue
                resp.raise_for_status()
                break
            except requests.exceptions.RequestException as exc:
                if attempt == max_retries - 1:
                    print(f"    ✗ request failed after {max_retries} attempts: {exc}")
                    return None
                time.sleep(5)
        else:
            return None

        elements = resp.json().get("elements", [])
        min_dist = None
        for el in elements:
            for pt in el.get("geometry", []):
                d = haversine_m(lat, lon, pt["lat"], pt["lon"])
                if min_dist is None or d < min_dist:
                    min_dist = d

        if min_dist is not None:
            return round(min_dist, 1)

    return None


def process_region(region_path: Path):
    with open(region_path, encoding="utf-8") as f:
        region = json.load(f)

    region_id = region["region_id"]
    country = region["country"]
    bbox = region["bbox"]
    zones = region["zones"]

    print(f"\n{'='*70}")
    print(f"REGION: {region['region_name']} ({country})")
    print(f"{'='*70}")

    print("Fetching real administrative boundaries from Overpass API...")
    boundaries = fetch_overpass_boundaries(bbox)
    print(f"  Found {len(boundaries)} named administrative boundaries in this region's bbox.\n")

    print("Matching zones to real boundary centroids...")
    seen_coords = {}
    needs_nominatim_fallback = []

    for zone in zones:
        if zone.get("lat") is not None and zone.get("lon") is not None:
            print(f"  ✓ {zone['name']}: using existing manually-verified pin ({zone['lat']}, {zone['lon']}) — not re-matched")
            continue
        match = match_zone_to_boundary(zone["name"], boundaries)
        if match:
            zone["lat"], zone["lon"] = match["lat"], match["lon"]
            key = (round(match["lat"], 4), round(match["lon"], 4))
            if key in seen_coords:
                print(f"  ⚠ DUPLICATE coordinate: {zone['name']} matches same point as {seen_coords[key]} — check manually")
            seen_coords[key] = zone["name"]
            print(f"  ✓ {zone['name']} -> matched OSM relation '{match['name']}': ({match['lat']:.5f}, {match['lon']:.5f})")
        else:
            needs_nominatim_fallback.append(zone)
            print(f"  ~ {zone['name']}: no distinct boundary found, will try Nominatim fallback")

    if needs_nominatim_fallback:
        print(f"\nFalling back to Nominatim for {len(needs_nominatim_fallback)} zone(s)...")
        for zone in needs_nominatim_fallback:
            coords = geocode_nominatim(zone["name"], zone["commune"], country)
            if coords:
                zone["lat"], zone["lon"] = coords
                print(f"  ✓ {zone['name']}: {coords} (Nominatim fallback — verify manually)")
            else:
                print(f"  ✗ {zone['name']}: still no result, left as null")
            time.sleep(1.1)

    def save_progress():
        out_path = ENRICHED_DIR / f"{region_id}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(region, f, indent=2, ensure_ascii=False)

    need_elevation = [z for z in zones if z.get("elevation_m") is None and z.get("lat") is not None]
    if need_elevation:
        print(f"\nFetching elevation for {len(need_elevation)} zones in one batch call...")
        coords = [(z["lat"], z["lon"]) for z in need_elevation]
        elevations = fetch_elevations_batch(coords)
        for zone, elev in zip(need_elevation, elevations):
            zone["elevation_m"] = elev
            print(f"  ✓ {zone['name']}: {elev} m")
        save_progress()

    need_water_dist = [z for z in zones if z.get("distance_to_water_m") is None and z.get("lat") is not None]
    if need_water_dist:
        print(f"\nFetching distance-to-water for {len(need_water_dist)} zones (one Overpass query each)...")
        for zone in need_water_dist:
            dist = fetch_distance_to_water(zone["lat"], zone["lon"])
            if dist is not None:
                zone["distance_to_water_m"] = dist
                print(f"  ✓ {zone['name']}: {dist} m to nearest water feature")
            else:
                print(f"  ✗ {zone['name']}: no water feature found (or request failed) — check manually")
            save_progress()
            time.sleep(3.0)

    save_progress()
    print(f"\nDone with {region['region_name']}. Written to {ENRICHED_DIR / f'{region_id}.json'}")


def main():
    region_files = sorted(REGIONS_DIR.glob("*.json"))
    if not region_files:
        print(f"No region files found in {REGIONS_DIR}")
        return

    print(f"Found {len(region_files)} region(s): {', '.join(f.stem for f in region_files)}")
    for region_path in region_files:
        process_region(region_path)

    print(f"\n{'='*70}")
    print("All regions processed. Review any ⚠ DUPLICATE or ~ fallback lines above.")


if __name__ == "__main__":
    main()
