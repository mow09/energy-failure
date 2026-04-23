# SAIDI / SAIFI Data Notes

## What is SAIDI?

**SAIDI** (System Average Interruption Duration Index) measures the total duration of sustained interruptions per customer per year, in minutes.

```
SAIDI = Σ(Customer interruption durations) / Total customers served
```

**SAIFI** (System Average Interruption Frequency Index) counts how many times per year a customer experiences an interruption.

```
SAIFI = Σ(Customers interrupted) / Total customers served
```

Both are reported with and without **exceptional events** (storms, floods, etc.).

## CEER Data — Extraction and Field Mapping

SAIDI values are extracted from **TABLE A 3** (Annex B) of the CEER Benchmarking
Report PDF — not from an Excel annex. TABLE A 3 is titled:
> "Unplanned interruptions excluding exceptional events, SAIDI (minutes per customer per year)"

The extraction is automated via `scripts/fetch_ceer.py` (uses `pdfplumber`).
The join key is the country name → NUTS `CNTR_CODE` via a hardcoded map.

For the full ETL lineage including country-by-country source decisions, see
[`docs/etl.md`](etl.md).

| GeoJSON field | Description | Source |
|---|---|---|
| `cntr_code` | NUTS CNTR_CODE (join key) | Eurostat GISCO NUTS-0 |
| `saidi_without_ee` | SAIDI excl. exceptional events (min/year) | CEER TABLE A 3, col 2018 |
| `saidi_source` | Which report this value came from | written by build script |
| `data_year` | Statistics reference year | 2018 (most recent in series) |
| `has_data` | False for countries not in CEER | computed |

## German Data (Bundesnetzagentur) — Bundesland Level

The BNetzA Monitoringbericht contains tables for each Bundesland.
Join via `nuts_id` using NUTS-1 codes:

| Bundesland | NUTS-1 Code |
|---|---|
| Baden-Württemberg | DE1 |
| Bayern | DE2 |
| Berlin | DE3 |
| Brandenburg | DE4 |
| Bremen | DE5 |
| Hamburg | DE6 |
| Hessen | DE7 |
| Mecklenburg-Vorpommern | DE8 |
| Niedersachsen | DE9 |
| Nordrhein-Westfalen | DEA |
| Rheinland-Pfalz | DEB |
| Saarland | DEC |
| Sachsen | DED |
| Sachsen-Anhalt | DEE |
| Schleswig-Holstein | DEF |
| Thüringen | DEG |

## SAIDI Benchmark Values (Europe, ca. 2020)

For choropleth classification reference:

| Category | SAIDI range (min/year, without EE) |
|---|---|
| Excellent | < 15 |
| Good | 15 – 40 |
| Average | 40 – 80 |
| Below average | 80 – 200 |
| Poor | > 200 |

Notable values (approx.):
- Germany: ~12 min (among the best in Europe)
- Netherlands: ~20 min
- France: ~60 min
- Poland: ~150 min
- Romania: ~300+ min

## Choropleth Style Recommendation

For MapStore / GeoServer SLD, use a **5-class sequential color ramp** (e.g. ColorBrewer `YlOrRd`):
- `#ffffb2` → `#fecc5c` → `#fd8d3c` → `#f03b20` → `#bd0026`

Breaks: 0, 20, 60, 150, 300, max
