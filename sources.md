# Data Source Catalog — European / German Energy Failures

## 1. ENTSO-E Transparency Platform
**Topic:** Generation unit unavailabilities, transmission infrastructure outages  
**Geography:** Europe (all ENTSO-E member countries)  
**Spatial granularity:** Bidding zone / control area (can be joined to NUTS regions)  
**Temporal coverage:** 2014 – present, near-real-time  
**Update frequency:** Continuous

| Property | Value |
|---|---|
| URL | https://transparency.entsoe.eu |
| API base | `https://transparency.entsoe.eu/api` |
| Docs | https://transparency.entsoe.eu/content/static_content/Static%20content/web%20api/Guide.html |
| Auth | API key (free registration) |
| Format | XML (Zip archives), parseable with `entsoe-py` |
| License | ENTSO-E Terms of Use (non-commercial free) |

**Relevant document types:**
- `A77` – Unavailability of production units
- `A78` – Unavailability of offshore grid infrastructure
- `A79` – Unavailability of transmission infrastructure
- `A80` – Unavailability of generation units (planned)

**Script:** `scripts/fetch_entso.py`

---

## 2. CEER Benchmarking Report on Quality of Electricity Supply
**Topic:** SAIDI, SAIFI, MAIFI reliability indicators per EU country  
**Geography:** EU member states + Norway, Switzerland  
**Spatial granularity:** Country (can be joined to NUTS-0 boundaries)  
**Temporal coverage:** Annual statistics, published with ~1 year lag

| Property | Value |
|---|---|
| Publisher | Council of European Energy Regulators (CEER) |
| URL | https://www.ceer.eu/documents/104400/6142028/C19-EQS-62-03_Benchmarking+report+6.1_27+Feb+2020.pdf |
| Latest report search | https://www.ceer.eu/benchmarking-report |
| Format | PDF + Excel data annex |
| License | Open (CEER public reports) |

**Key metrics:**
- `SAIDI` — System Average Interruption Duration Index (minutes/year per customer)
- `SAIFI` — System Average Interruption Frequency Index (interruptions/year)
- Reported with and without exceptional events (storms, ice, etc.)

**Notes:** Data must be manually extracted from the Excel annex and joined to NUTS-0.  
See `docs/saidi_notes.md` for the field mapping.

---

## 3. Bundesnetzagentur — Störungs- und Versorgungsunterbrechungsstatistik
**Topic:** German-specific outage statistics at federal state (Bundesland) level  
**Geography:** Germany  
**Spatial granularity:** Bundesland (NUTS-1) and sometimes district (NUTS-3)

| Property | Value |
|---|---|
| Publisher | Bundesnetzagentur (BNetzA) |
| URL | https://www.bundesnetzagentur.de/DE/Sachgebiete/ElektrizitaetundGas/Unternehmen_Institutionen/Versorgungssicherheit/Versorgungsunterbrechungen/start.html |
| Monitoringbericht | https://www.bundesnetzagentur.de/monitoringbericht |
| Format | PDF + Excel |
| License | Open Government Data (dl-de/by-2-0) |

**Key fields available:**
- Interruptions per Bundesland (planned / unplanned)
- SAIDI per federal state
- Causes: weather, equipment failure, external influence, etc.

---

## 4. Eurostat GISCO — NUTS Boundaries
**Topic:** Administrative boundaries for spatial joins  
**Geography:** EU27 + EEA  
**Spatial granularity:** NUTS-0 (countries), NUTS-1 (major regions), NUTS-2, NUTS-3

| Property | Value |
|---|---|
| URL | https://gisco-services.ec.europa.eu/distribution/v2/nuts/ |
| GeoJSON endpoint | `https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_{scale}M_{year}_{crs}.geojson` |
| Example (NUTS-0, 1:10M, 2021, EPSG:4326) | `https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_2021_4326.geojson` |
| Format | GeoJSON, SHP, GPKG, SVG |
| License | Eurostat © (free for non-commercial and commercial use with attribution) |

**Script:** `scripts/fetch_nuts.sh`

---

## 5. WRI Global Power Plant Database (GPPD)
**Topic:** Power plant locations, fuel type, installed capacity  
**Geography:** Worldwide (filtered to Europe / Germany)  
**Spatial granularity:** Point (individual plant)

| Property | Value |
|---|---|
| Publisher | World Resources Institute |
| URL | https://datasets.wri.org/dataset/globalpowerplantdatabase |
| Direct download | `https://datasets.wri.org/dataset/globalpowerplantdatabase/resource/...` |
| Format | CSV (with lat/lon), also as GeoJSON after conversion |
| License | Creative Commons Attribution 4.0 (CC BY 4.0) |

**Key fields:**
- `gppd_idnr`, `name`, `country`, `fuel1`, `capacity_mw`, `latitude`, `longitude`
- `commissioning_year`, `owner`, `source`

**Script:** `scripts/fetch_wri.sh`

---

## 6. OpenStreetMap — Power Grid via Overpass API
**Topic:** Transmission lines, substations, power plants, cables  
**Geography:** Worldwide (query filtered to Europe / Germany)  
**Spatial granularity:** Individual infrastructure elements (points, lines, polygons)

| Property | Value |
|---|---|
| Overpass API | https://overpass-api.de/api/interpreter |
| Overpass Turbo | https://overpass-turbo.eu |
| Format | GeoJSON (via `overpy` or direct Overpass JSON output) |
| License | ODbL (OpenStreetMap contributors) — share-alike |

**Relevant OSM tags:**
```
power=line          # transmission lines
power=substation    # substations / Umspannwerke
power=plant         # power plants
power=tower         # pylons
voltage=110000;220000;380000  # high-voltage only
```

**Script:** `scripts/fetch_osm_grid.py`

---

## 7. EU Energy Atlas / SETIS (JRC)
**Topic:** Renewable energy potential, grid infrastructure  
**Geography:** EU  
**Spatial granularity:** Raster + vector

| Property | Value |
|---|---|
| Publisher | JRC (Joint Research Centre) |
| URL | https://setis.ec.europa.eu/maps-and-data/energyatlas |
| WMS | `https://setis.ec.europa.eu/ENERGYATLAS/services/ows?service=WMS` |
| Format | WMS, WFS (directly usable in MapStore) |
| License | Open (CC BY 4.0) |

**Notes:** Can be added directly as an external WMS layer in MapStore without downloading.

---

## 8. Blackout Events — Historical Major Outages
**Topic:** Major grid failure events (dates, affected area, cause)  
**Geography:** Europe / Germany  
**Spatial granularity:** Country / region (manually georeferenced)

| Property | Value |
|---|---|
| Primary reference | Wikipedia "List of major power outages" |
| Structured DB | IEEE Power Engineering Society incident reports |
| EU crisis events | https://www.entsoe.eu/publications/system-operations-reports/ |
| Format | Manual data compilation → GeoJSON |

**Notable German / European events for annotation:**
- 2006-11-04: European power grid disturbance (UCTE cascade)
- 2003-09-28: Italy blackout (affects SE France, Switzerland)
- 2019-01-10: Romanian grid incident
- 2025-04-28: Iberian Peninsula blackout (Spain/Portugal)

---

## Summary Table

| # | Source | Geography | Granularity | Format | License | Auto-fetch |
|---|---|---|---|---|---|---|
| 1 | ENTSO-E | Europe | Bidding zone | XML/API | ENTSO-E ToU | `fetch_entso.py` |
| 2 | CEER | EU+EEA | Country | Excel | Open | Manual |
| 3 | BNetzA | Germany | Bundesland | Excel | dl-de/by-2-0 | Manual |
| 4 | Eurostat GISCO | EU | NUTS 0–3 | GeoJSON | Eurostat © | `fetch_nuts.sh` |
| 5 | WRI GPPD | Global | Point | CSV | CC BY 4.0 | `fetch_wri.sh` |
| 6 | OSM Overpass | Global | Element | GeoJSON | ODbL | `fetch_osm_grid.py` |
| 7 | JRC SETIS | EU | Raster/Vector | WMS/WFS | CC BY 4.0 | External WMS |
| 8 | Events DB | Europe | Country/Region | Manual GeoJSON | — | Manual |
