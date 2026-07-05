# FloodGuard WA — Phase 1

Flood early-warning web platform for West Africa's Gulf of Guinea coast. Phase 1: weather-based prediction, no hardware yet. Multi-country by design — each region is its own data file with its own citation.

## Regions covered

| Region | Country | Zones | Source |
|---|---|---|---|
| Grand Nokoué (Cotonou, Abomey-Calavi, Sèmè-Podji) | Benin | 17 | Houessinon et al., 2022 |
| Abidjan District | Côte d'Ivoire | 13 | Danumah et al., 2016 |

Planned next: Accra (Ghana), Lomé (Togo), Lagos (Nigeria) — see "Adding a new region" below.

## Data structure

```
data/
├── regions/           ← one file per country/city: seed data + citation + bbox
│   ├── benin_grand_nokoue.json
│   └── cote_divoire_abidjan.json
└── enriched/          ← pipeline output: same structure, with real coordinates/
                          elevation/distance filled in. Git-ignored — regenerate
                          by running the pipeline script.
```

Adding a new region means adding a new file to `data/regions/` — the pipeline and backend already loop over whatever's there, no code changes required for a new city.

## What's real vs. placeholder right now

**Real (Benin/Grand Nokoué):**
- Risk band classification (High / Moderate / Low) for 13 Cotonou arrondissements + Godomey, Calavi, Agblangandan, Djrégbé, Kpanroun — sourced from Houessinon et al. 2022 (see `data/regions/benin_grand_nokoue.json` for full citation)
- Elevation thresholds (0–23.33m = high risk, etc.) — from the same study
- Relative factor weights (rainfall ~36%, water proximity 21%, elevation 4%) — from the study's AHP analysis
- Coordinates for all 13 arrondissements: matched to real OSM administrative boundary relations via Overpass API, cross-checked for duplicates
- 1er Arrondissement elevation: confirmed 5.0m via live Open-Meteo API call
- Calavi coordinates: manually corrected to the actual town center (6.4485, 2.3557) after the automated match had grabbed the whole Abomey-Calavi commune boundary instead — verified against multiple independent sources
- Godomey and Djrégbé coordinates: independently cross-checked against outside sources (Mapcarta/OSM) and confirmed accurate — Djrégbé's low elevation reading is real, not an error; it's simply not a strong risk factor in this flat delta terrain (elevation only carries 4% weight in the study's model)

**Real but lower-confidence (Abidjan):**
- Risk band for 8 municipalities (Abobo, Yopougon, Adjamé, Attécoubé, Koumassi, Port-Bouët, Marcory, Treichville) is a direct, explicit High classification from Danumah et al. 2016.
- Cocody, Plateau, and Bingerville are inferred as Moderate through interpretive judgment (see `_verification` notes in the data file) since the study's hazard-map and final-risk-map lists don't perfectly agree for these three — flagged rather than hidden.
- Anyama and Songon are inferred as Low by absence from the study's high-risk lists, not an explicit Low classification — genuinely the weakest-evidence zones in the dataset right now.
- Coordinates not yet fetched — run the pipeline script to populate via the same Overpass method proven for Benin.
- Important: Abidjan's underlying AHP formula is structurally different from Benin's (multiplicative Hazard × Vulnerability, using slope instead of elevation) — our shared prediction engine doesn't replicate either study's exact formula, it uses one consistent formula across all regions with each study's real risk classification as ground truth. See `methodology_note` in each region file.


**Still placeholder (flagged with TODO in code):**
- Historical/vulnerability factor — currently just `True` for High/Moderate bands, `False` for Low. Real version would incorporate the study's population density and land-use weights separately.

**Now real (as of this update):**
- Rainfall — `/api/risk-score/{zone_id}` calls Open-Meteo live: forecast rainfall (next 3 days) and accumulated rainfall (past 14 days), in a single API request. No more circular placeholder logic.
- Formula weights rebalanced — the `historical_vulnerability` weight was originally set to 0.39 arbitrarily (just to make weights sum to 1.0), which made it the single biggest driver of the score (57% of one real test on 1er Arrondissement), drowning out the live rainfall signal. Rebalanced so combined rainfall weight is 56% (up from 36%) and historical flag is 19% (down from 39%). Water proximity (21%) and elevation (4%) are untouched since those ARE from the real study.
- Distance to water — the pipeline (`geocode_and_elevation.py`) now queries Overpass API per zone for the nearest real water feature (river, lagoon, coastline, lake), expanding the search radius (500m → 10km) until something is found. Replaces the old hardcoded 100m-for-every-zone placeholder. Run the pipeline again to populate `distance_to_water_m` for all 17 zones.

## Setup

**If you're upgrading from the single-region version:** the old flat `data/zones_seed.json` and `data/zones_enriched.json` are gone, replaced by `data/regions/*.json` and `data/enriched/*.json`. Your previously-fetched Benin coordinates/elevation/distance data isn't automatically migrated — the pipeline will re-fetch them for `benin_grand_nokoue.json` (only 1er Arrondissement and Calavi are pre-filled, same as before). This costs one more pipeline run but keeps the new structure clean.

### 1. Enrich the zone dataset with real coordinates + elevation

```bash
cd data-pipeline
pip install requests
python geocode_and_elevation.py
```

This processes **every region file** in `data/regions/` in one run — currently Benin and Abidjan. Output goes to `data/enriched/<region_id>.json`, one file per region, so a crash or rate-limit in one region doesn't lose progress in another.

**Important:** edit the `HEADERS` User-Agent in the script with your real contact info before running — Nominatim requires this and will block generic/missing User-Agents.

### 2. Run the backend

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then visit `http://localhost:8000/api/zones` and `http://localhost:8000/api/risk-score/cotonou-1`.

### 3. Run the frontend

```bash
cd ../frontend
npm install
cp .env.local.example .env.local
npm run dev
```

Visit `http://localhost:3000`. Make sure the backend (`uvicorn`) is running first — the frontend calls it directly for zones and live risk scores.

**Design notes:** dark storm-water palette (not the generic light/cream template), Spectral serif for headlines and risk labels, Inter for body text, IBM Plex Mono for data readouts. The signature element is the **waterline divider** at the top of the page — its height and color are driven directly by the selected zone's real risk score, not decorative. Language defaults to French (primary audience: Cotonou), toggleable to English, persisted in the browser.

## Immediate next steps, in order

1. ~~Run the pipeline script, confirm real elevation values land near what the study's thresholds predict~~ ✅ done
2. ~~Wire real Open-Meteo rainfall forecast into the backend~~ ✅ done
3. ~~Replace the hardcoded distance-to-water with a real Overpass calculation~~ ✅ done
4. ~~Scaffold the Next.js frontend~~ ✅ done — bilingual FR/EN, real backend data, waterline signature visual
5. Validate the whole pipeline against the West Africa flooding happening right now (Côte d'Ivoire, Ghana, Benin) as a live test case
6. CORS: backend currently allows all origins (`allow_origins=["*"]`) for dev convenience — tighten to the real frontend domain before any public deployment

## Known issue, deliberately deferred

**Band-threshold boundary sensitivity:** risk scores use hard cutoffs (0.25 / 0.5 / 0.75) to assign Low/Moderate/High/Critical. A real test on 1er Arrondissement landed at 0.499 — one thousandth below the High threshold — meaning a live rainfall fluctuation of under 2mm was enough to flip its classification between two runs. Decided (2026-07) to leave as-is for now and revisit once the frontend exists and there's more real-world testing to inform whether this needs hysteresis/buffer zones or is fine as-is.

**Next.js version — must upgrade before any public deployment:** `frontend/package.json` currently pins Next.js ^14.2. `npm audit` (2026-07) flags several server-side CVEs (SSRF, cache poisoning, request smuggling, Server Components DoS). Confirmed via Vercel's own advisories that 13.x/14.x are **not** getting patches for these — only 15.x/16.x are. Fine for local development against localhost, but do not deploy this publicly on 14.x. Upgrade to the latest patched 16.x release first, test the App Router/config changes that come with it, then deploy.
