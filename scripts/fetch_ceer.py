#!/usr/bin/env python3
"""
fetch_ceer.py — Download CEER 7th Benchmarking Report PDF and extract SAIDI table.

Source: 7th CEER-ECRB Benchmarking Report on Quality of Electricity and Gas Supply
        Published: April 2024  |  Data year: 2018
        PDF: https://www.ceer.eu/wp-content/uploads/2024/04/7th-Benchmarking-Report-2022.pdf
        License: Open (CEER public report)

Note:   The report title uses "2022" as the edition identifier, but the SAIDI
        time series (TABLE A 3, Annex B) covers 2010–2018.  We extract the
        2018 column — the most recent year available in the report.

Output: data/raw/ceer/saidi_ceer7.csv  — import by build_saidi_europe.py

Requires: pdfplumber, requests  (install via: pip install -r requirements.txt)

Usage:
  .venv/bin/python scripts/fetch_ceer.py           # download + extract
  .venv/bin/python scripts/fetch_ceer.py --force   # re-download even if cached
  .venv/bin/python scripts/fetch_ceer.py --debug   # show unmapped country names
"""

import argparse
import csv
import re
import sys
from datetime import date
from pathlib import Path

import pdfplumber
import requests

ROOT    = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "ceer"
OUT_CSV = RAW_DIR / "saidi_ceer7.csv"

REPORT = {
    "number":     7,
    "name":       "7th CEER-ECRB Benchmarking Report on Quality of Electricity and Gas Supply",
    "published":  "April 2024",
    "data_year":  2018,
    "pdf_url":    "https://www.ceer.eu/wp-content/uploads/2024/04/7th-Benchmarking-Report-2022.pdf",
    "pdf_file":   "ceer7_2024_quality_report.pdf",
    "table":      "TABLE A 3 — Unplanned interruptions excl. exceptional events, SAIDI (min/customer/year)",
}

# ─── Country name → NUTS CNTR_CODE ─────────────────────────────────────────
# CEER uses full English country names; NUTS uses 2-letter codes.
# Greece is EL in NUTS (not GR). Kosovo is XK (not ISO-standard).
COUNTRY_MAP: dict[str, str] = {
    "Albania":              "AL",
    "Austria":              "AT",
    "Belgium":              "BE",
    "Bosnia and Herzegovina": "BA",
    "Bosnia-Herzegovina":   "BA",
    "Bulgaria":             "BG",
    "Croatia":              "HR",
    "Cyprus":               "CY",
    "Czech Republic":       "CZ",
    "Czechia":              "CZ",
    "Denmark":              "DK",
    "Estonia":              "EE",
    "Finland":              "FI",
    "France":               "FR",
    "Germany":              "DE",
    "Great Britain":        "UK",
    "Greece":               "EL",
    "Hungary":              "HU",
    "Iceland":              "IS",
    "Ireland":              "IE",
    "Italy":                "IT",
    "Kosovo":               "XK",
    "Latvia":               "LV",
    "Liechtenstein":        "LI",
    "Lithuania":            "LT",
    "Luxembourg":           "LU",
    "Malta":                "MT",
    "Moldova":              "MD",
    "Montenegro":           "ME",
    "Netherlands":          "NL",
    "Netherlands, The":     "NL",
    "North Macedonia":      "MK",
    "Norway":               "NO",
    "Poland":               "PL",
    "Portugal":             "PT",
    "Romania":              "RO",
    "Serbia":               "RS",
    "Slovakia":             "SK",
    "Slovenia":             "SI",
    "Spain":                "ES",
    "Sweden":               "SE",
    "Switzerland":          "CH",
    "Turkey":               "TR",
    "Ukraine":              "UA",
    "United Kingdom":       "UK",
}


def download_pdf(force: bool = False) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    pdf_path = RAW_DIR / REPORT["pdf_file"]
    if pdf_path.exists() and not force:
        print(f"  PDF cached: {pdf_path}")
        return pdf_path
    print(f"  Downloading {REPORT['name']} ...")
    print(f"  URL: {REPORT['pdf_url']}")
    r = requests.get(REPORT["pdf_url"], stream=True, timeout=120)
    r.raise_for_status()
    with open(pdf_path, "wb") as f:
        for chunk in r.iter_content(chunk_size=8192):
            f.write(chunk)
    mb = pdf_path.stat().st_size / 1_048_576
    print(f"  Saved: {pdf_path} ({mb:.1f} MB)")
    return pdf_path


def parse_number(cell: str | None) -> float | None:
    if not cell:
        return None
    cell = str(cell).strip().replace(" ", "")
    if not cell:
        return None
    # Thousands-separator comma: "3,939.60" → "3939.60"  (comma before dot)
    # Decimal comma:             "13,91"    → "13.91"     (comma, no dot)
    if ',' in cell and '.' in cell:
        # Both present → comma is thousands separator, dot is decimal
        cell = cell.replace(',', '')
    elif ',' in cell:
        # Only comma → treat as decimal separator
        cell = cell.replace(',', '.')
    try:
        v = float(cell)
        return v if 0.1 <= v <= 50000 else None
    except ValueError:
        return None


def clean_country(raw: str) -> str:
    """Normalise a country cell: strip footnote digits, asterisks, and variants."""
    name = re.sub(r'\d+$', '', str(raw)).strip()   # trailing footnote numbers
    name = name.replace("*", "").strip()            # Kosovo*
    if "Netherlands" in name:
        name = "Netherlands"                        # "Netherlands, The"
    return name


def extract_table_a3(pdf_path: Path, debug: bool = False) -> list[dict]:
    """
    Extract SAIDI without EE (2018 column) from TABLE A 3.

    TABLE A 3: Unplanned interruptions excluding exceptional events, SAIDI
    Location : Annex B, confirmed page 242 in ceer7_2024_quality_report.pdf
    Columns  : Country, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, 2018
    We take  : 2018 column (saidi_without_ee)
    """
    TARGET = "TABLE A 3"
    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        print(f"  Searching {total} pages for {TARGET} ...")
        # Scan a generous window; table is on page 242 in the known PDF
        for pg_idx in range(min(230, total), min(260, total)):
            page = pdf.pages[pg_idx]
            text = page.extract_text() or ""
            if TARGET not in text:
                continue
            for t in page.extract_tables():
                if not t or len(t) < 10:
                    continue
                header = [str(c).strip() if c else "" for c in t[0]]
                if header[0] != "Country":
                    continue
                if "2018" not in header:
                    continue
                col_2018 = header.index("2018")
                print(f"  {TARGET} found on page {pg_idx + 1} ({len(t) - 1} data rows)")

                rows = []
                for row in t[1:]:
                    if not row or not row[0]:
                        continue
                    name = clean_country(str(row[0]))
                    code = COUNTRY_MAP.get(name)
                    if not code:
                        if debug:
                            print(f"    Unmapped country: {row[0]!r} → cleaned: {name!r}")
                        continue
                    val = parse_number(row[col_2018] if col_2018 < len(row) else None)
                    rows.append({
                        "cntr_code":        code,
                        "country_name":     name,
                        "saidi_without_ee": val,
                    })
                return rows
    return []


def write_csv(rows: list[dict], out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        f.write(f"# Source      : {REPORT['name']}\n")
        f.write(f"# Published   : {REPORT['published']}\n")
        f.write(f"# Data year   : {REPORT['data_year']}\n")
        f.write(f"# Table       : {REPORT['table']}\n")
        f.write(f"# PDF URL     : {REPORT['pdf_url']}\n")
        f.write(f"# Extracted   : {date.today().isoformat()}\n")
        f.write(f"# License     : Open (CEER public report)\n")
        f.write("#\n")
        writer = csv.DictWriter(
            f,
            fieldnames=["cntr_code", "country_name", "saidi_without_ee"],
        )
        writer.writeheader()
        writer.writerows(rows)
    print(f"  Written: {out_path} ({len(rows)} countries)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract SAIDI data from CEER PDF")
    parser.add_argument("--force", action="store_true", help="Re-download PDF even if cached")
    parser.add_argument("--debug", action="store_true", help="Print all candidate tables")
    args = parser.parse_args()

    pdf_path = download_pdf(force=args.force)

    rows = extract_table_a3(pdf_path, debug=args.debug)

    if not rows:
        print("\n  ERROR: TABLE A 3 not found in PDF.", file=sys.stderr)
        print("  Run with --debug to see unmapped country names.", file=sys.stderr)
        print("  Manual CSV format: cntr_code,country_name,saidi_without_ee", file=sys.stderr)
        sys.exit(1)

    write_csv(rows, OUT_CSV)
    print(f"\n  Data year : {REPORT['data_year']} (most recent year in TABLE A 3)")
    print(f"  Next step : python scripts/build_saidi_europe.py --year 2018 --csv {OUT_CSV}")


if __name__ == "__main__":
    main()
