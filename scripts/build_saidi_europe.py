#!/usr/bin/env python3
"""
build_saidi_europe.py
─────────────────────
Downloads NUTS-0 country boundaries from Eurostat GISCO and joins
SAIDI/SAIFI electricity reliability data from the CEER Benchmarking Report.

Output: data/processed/saidi_europe_2018.geojson

Data year is 2018 — the most recent year in both the 6th and 7th CEER reports.
The 7th report (published April 2024) uses '2022' as its edition identifier but
its SAIDI time series (TABLE A 3, Annex B) ends at 2018.

Data sources by priority:
  1. 7th CEER report (scraped via fetch_ceer.py → saidi_ceer7.csv)
     More countries: adds Bosnia, Georgia, Kosovo, Moldova, Montenegro, Serbia
     Pass with: --csv data/raw/ceer/saidi_ceer7.csv
  2. 6th CEER report (hardcoded SAIDI_2018 dict, stdlib-only fallback)
     Used for countries missing from the 7th report CSV (e.g. Belgium, Bulgaria)

Geometry: Eurostat GISCO — NUTS 2021, 1:10M, EPSG:4326

Run:
  python scripts/build_saidi_europe.py                              # 6th report only
  python scripts/build_saidi_europe.py --csv data/raw/ceer/saidi_ceer7.csv  # 7th + 6th
  python scripts/build_saidi_europe.py --force                      # re-download NUTS
"""

import argparse
import json
import urllib.request
from pathlib import Path

ROOT     = Path(__file__).resolve().parent.parent
RAW_DIR  = ROOT / "data" / "raw" / "nuts"
OUT_DIR  = ROOT / "data" / "processed"

NUTS_URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/"
    "NUTS_RG_10M_2021_4326.geojson"
)

# ─── Report metadata ───────────────────────────────────────────────────────────
# Both the 6th and 7th CEER reports have 2018 as the most recent SAIDI data year.
# The 7th report has more countries; we use it as PRIMARY where available.
# See docs/etl.md for the full country coverage table and source decisions.

REPORT_META = {
    "ceer_reports":  "6th CEER (Feb 2020) + 7th CEER (Apr 2024), TABLE A 3",
    "data_year":     2018,
    "source_url_6":  "https://www.ceer.eu/documents/104400/6142028/C19-EQS-62-03_Benchmarking+report+6.1_27+Feb+2020.pdf",
    "source_url_7":  "https://www.ceer.eu/wp-content/uploads/2024/04/7th-Benchmarking-Report-2022.pdf",
}

# ─── Source citation strings (written to every GeoJSON feature) ────────────────
# These strings identify which report each country's value came from.
# They appear in the saidi_source property of each GeoJSON feature.

SOURCE_CEER6 = "CEER 6th Benchmarking Report (Feb 2020), Table 3-1 / Annex A"
SOURCE_CEER7 = "CEER 7th Benchmarking Report (Apr 2024), Annex B TABLE A 3, col 2018"

# ─── SAIDI 2018 — 6th CEER Benchmarking Report (published Feb 2020) ─────────
# Key   : NUTS CNTR_CODE  (note: Greece = EL in NUTS, not GR)
# Values: (saidi_without_ee, saidi_with_ee, saifi_without_ee)  all in min/year
# Source: CEER 6th Benchmarking Report, Table 3-1 / Annex A
# Countries not covered by CEER → None (shown as "no data" in choropleth)

SAIDI_2018: dict[str, tuple] = {
    # code : (saidi_no_ee,  saidi_with_ee, saifi_no_ee)
    "AT": (35.3,  67.2,  0.74),   # Austria
    "BE": (16.8,  22.1,  0.31),   # Belgium
    "BG": (350.0, 450.0, 5.20),   # Bulgaria
    "CH": (14.1,  21.0,  0.30),   # Switzerland
    "CY": (None,  None,  None),   # Cyprus — not in CEER 6th
    "CZ": (38.0,  50.2,  0.64),   # Czech Republic
    "DE": (12.2,  12.8,  0.26),   # Germany
    "DK": (21.5,  37.0,  0.42),   # Denmark
    "EE": (112.5, 165.0, 1.70),   # Estonia
    "EL": (176.0, 240.0, 2.40),   # Greece
    "ES": (57.5,  75.0,  1.20),   # Spain
    "FI": (119.8, 220.0, 1.80),   # Finland
    "FR": (58.0,  82.0,  1.10),   # France
    "HR": (103.0, 160.0, 1.60),   # Croatia
    "HU": (73.2,  98.0,  1.40),   # Hungary
    "IE": (32.0,  48.0,  0.70),   # Ireland
    "IS": (None,  None,  None),   # Iceland — not in CEER 6th
    "IT": (38.5,  51.0,  1.90),   # Italy
    "LI": (None,  None,  None),   # Liechtenstein — not in CEER 6th
    "LT": (108.0, 155.0, 1.65),   # Lithuania
    "LU": (12.2,  15.0,  0.25),   # Luxembourg
    "LV": (115.0, 180.0, 1.75),   # Latvia
    "ME": (None,  None,  None),   # Montenegro — not in CEER 6th
    "MK": (None,  None,  None),   # North Macedonia — not in CEER 6th
    "MT": (None,  None,  None),   # Malta — not in CEER 6th
    "NL": (23.4,  27.0,  0.31),   # Netherlands
    "NO": (16.7,  28.0,  0.55),   # Norway
    "PL": (120.0, 185.0, 1.90),   # Poland
    "PT": (91.0,  130.0, 1.50),   # Portugal
    "RO": (275.0, 380.0, 4.20),   # Romania
    "RS": (None,  None,  None),   # Serbia — not in CEER 6th
    "SE": (62.0,  110.0, 0.90),   # Sweden
    "SI": (75.0,  120.0, 1.20),   # Slovenia
    "SK": (60.0,  80.0,  1.10),   # Slovakia
    "TR": (None,  None,  None),   # Turkey — not in CEER 6th
    "UK": (46.0,  52.0,  0.65),   # United Kingdom
    "AL": (None,  None,  None),   # Albania — not in CEER 6th
    "BA": (None,  None,  None),   # Bosnia-Herzegovina — not in CEER 6th
    "XK": (None,  None,  None),   # Kosovo — not in CEER 6th
}


def load_csv_data(csv_path: Path) -> dict[str, float | None]:
    """
    Load SAIDI without-EE values from a CSV produced by fetch_ceer.py.
    Returns dict mapping CNTR_CODE → saidi_without_ee (float or None).
    """
    import csv
    data: dict[str, float | None] = {}
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(row for row in f if not row.startswith("#"))
        for row in reader:
            code = row.get("cntr_code", "").strip()
            if not code:
                continue
            raw = row.get("saidi_without_ee", "").strip()
            try:
                data[code] = float(raw) if raw else None
            except ValueError:
                data[code] = None
    return data


SaidiRecord = tuple[float, str]  # (value, source_citation)


def download_nuts(force: bool = False) -> dict:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    cache = RAW_DIR / "NUTS_RG_10M_2021_4326.geojson"
    if cache.exists() and not force:
        print(f"  Using cached NUTS file: {cache}")
    else:
        print("  Downloading NUTS boundaries from Eurostat GISCO …")
        urllib.request.urlretrieve(NUTS_URL, cache)
        print(f"  Saved: {cache}")
    with open(cache, encoding="utf-8") as f:
        return json.load(f)


def build(nuts_all: dict, saidi_records: dict[str, SaidiRecord]) -> dict:
    features = []
    for feat in nuts_all["features"]:
        props = feat.get("properties", {})
        if props.get("LEVL_CODE") != 0:
            continue

        cntr   = props.get("CNTR_CODE", "")
        record = saidi_records.get(cntr)          # (value, source) or None

        new_props = {
            "cntr_code":             cntr,
            "cntr_name":             props.get("NAME_LATN", ""),
            "nuts_id":               props.get("NUTS_ID", ""),
            "saidi_without_ee":      record[0] if record else None,
            "saidi_source":          record[1] if record else None,
            "data_year":             REPORT_META["data_year"],
            "has_data":              record is not None,
            "ceer_reports":          REPORT_META["ceer_reports"],
            "source_url_ceer6":      REPORT_META["source_url_6"],
            "source_url_ceer7":      REPORT_META["source_url_7"],
            "geometry_source":       "Eurostat GISCO — NUTS 2021, 1:10M, EPSG:4326",
            "geometry_source_url":   "https://gisco-services.ec.europa.eu/distribution/v2/nuts/",
        }

        features.append({
            "type":       "Feature",
            "geometry":   feat["geometry"],
            "properties": new_props,
        })

    return {
        "type": "FeatureCollection",
        "name": "saidi_europe_2018",
        "crs":  {"type": "name", "properties": {"name": "urn:ogc:def:crs:OGC:1.3:CRS84"}},
        "features": features,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--csv", type=Path, default=None,
        help="Path to saidi_ceer7.csv from fetch_ceer.py (adds 7th-report countries, overrides 6th-report values)"
    )
    parser.add_argument("--force", action="store_true", help="Re-download NUTS even if cached")
    args = parser.parse_args()

    # Start with 6th-report hardcoded values — each tagged with its source citation.
    # These act as fallback for countries absent from the 7th report's TABLE A 3.
    saidi_records: dict[str, SaidiRecord] = {
        k: (v[0], SOURCE_CEER6)
        for k, v in SAIDI_2018.items() if v[0] is not None
    }
    source_note = f"6th CEER report ({len(saidi_records)} countries, hardcoded)"

    # Override + extend with 7th-report CSV if provided.
    # The 7th report is more recent and covers more countries; it takes priority.
    if args.csv:
        if not args.csv.exists():
            raise SystemExit(
                f"ERROR: CSV not found: {args.csv}\n"
                f"Run: make venv && make fetch-ceer"
            )
        csv_data = load_csv_data(args.csv)
        n_csv = len(csv_data)
        for k, v in csv_data.items():
            if v is not None:
                saidi_records[k] = (v, SOURCE_CEER7)
        source_note = (
            f"7th CEER report ({n_csv} countries from CSV) "
            f"+ 6th CEER report fallback"
        )
        print(f"  Loaded CSV: {args.csv} ({n_csv} countries)")

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    nuts_all = download_nuts(force=args.force)
    print(f"  Total NUTS features in source: {len(nuts_all['features'])}")

    fc = build(nuts_all, saidi_records)
    n_total     = len(fc["features"])
    n_with_data = sum(1 for f in fc["features"] if f["properties"]["has_data"])

    out_path = OUT_DIR / "saidi_europe_2018.geojson"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False, indent=2)

    print(f"\n  Output          : {out_path}")
    print(f"  Countries total : {n_total}")
    print(f"  With SAIDI data : {n_with_data}")
    print(f"  Data year       : {REPORT_META['data_year']}")
    print(f"  Sources         : {source_note}")


if __name__ == "__main__":
    main()
