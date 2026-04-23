# ETL Documentation — SAIDI Europe

> **Purpose:** Document the complete data lineage from raw sources to
> `data/processed/saidi_europe_2018.geojson` so that the pipeline can be
> understood, verified, and extended by anyone working on this project.

---

## 1. What we are building

A GeoJSON choropleth layer showing **SAIDI** (System Average Interruption
Duration Index) per European country, suitable for a MapStore2 GeoStory.

SAIDI = average total minutes per year a customer spends without power.
Lower is better. Excludes *exceptional events* (storms, floods) for
cross-country comparability.

**Data year: 2018** — this is the most recent year available in the CEER
time series (see §3 for why this is 2018, not 2022).

Output file: `data/processed/saidi_europe_2018.geojson`

---

## 2. Sources

### 2a. CEER 7th Benchmarking Report (PRIMARY)

| Property | Value |
|---|---|
| Publisher | Council of European Energy Regulators (CEER) + ECRB |
| Title | 7th CEER-ECRB Benchmarking Report on the Quality of Electricity and Gas Supply |
| Edition year | 2022 (published April 2024) |
| **SAIDI data year** | **2018** (most recent year in the time series) |
| Format | PDF (32 MB) |
| URL | <https://www.ceer.eu/wp-content/uploads/2024/04/7th-Benchmarking-Report-2022.pdf> |
| License | Open — CEER public report |
| Coverage | 28 countries (see §5) |
| Table used | **TABLE A 3** — "Unplanned interruptions excl. exceptional events, SAIDI (min/customer/year)" |
| Location in PDF | Annex B, page 242 |
| Columns | Country, 2010, 2011, 2012, 2013, 2014, 2015, 2016, 2017, **2018** |

> **Important — the "2022" in the title is the edition name, not the data year.**
> CEER collects national statistics on a multi-year lag; the 7th edition
> surveyed regulators around 2022 but the electricity SAIDI time series only
> covers up to 2018. All figures (bar charts, tables) in Annex B end at 2018.

### 2b. CEER 6th Benchmarking Report (FALLBACK)

| Property | Value |
|---|---|
| Publisher | CEER |
| Title | 6th CEER Benchmarking Report on the Quality of Electricity and Gas Supply |
| Published | February 2020 |
| **SAIDI data year** | **2018** |
| Format | PDF |
| URL | <https://www.ceer.eu/documents/104400/6142028/C19-EQS-62-03_Benchmarking+report+6.1_27+Feb+2020.pdf> |
| Coverage | 27 countries (fewer than 7th edition) |
| Where used | Hardcoded `SAIDI_2018` dict in `scripts/build_saidi_europe.py` |
| Purpose | Fallback for countries absent from TABLE A 3 of the 7th report: **BE, BG, EE, FI, NO** |

Values were manually transcribed from Table 3-1 / Annex A of the 6th report.

### 2c. Eurostat GISCO NUTS-0 Boundaries (GEOMETRY)

| Property | Value |
|---|---|
| Publisher | Eurostat — GISCO (Geographic Information System of the COmmission) |
| Dataset | NUTS 2021 — NUTS_RG_10M_2021_4326.geojson |
| Resolution | 1:10M |
| CRS | EPSG:4326 (WGS 84) |
| URL | <https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/NUTS_RG_10M_2021_4326.geojson> |
| License | Eurostat © — free use with attribution |
| NUTS level used | Level 0 (CNTR_CODE = country) |
| Cached at | `data/raw/nuts/NUTS_RG_10M_2021_4326.geojson` (gitignored) |

---

## 3. Extraction

### 3a. `scripts/fetch_ceer.py` — PDF → CSV

**What it does:**

1. Downloads the CEER 7th report PDF from the URL above into
   `data/raw/ceer/ceer7_2024_quality_report.pdf` (cached; skipped if already present).
2. Opens the PDF with `pdfplumber` and scans pages 230–260 for the text marker
   `TABLE A 3`.
3. Finds the table on that page whose first header cell is `Country` and which
   contains a `2018` column.
4. Extracts the `2018` column value for each country row.
5. Normalises country names (strips footnote digits, `*` suffix, "Netherlands, The"
   variant) and maps them to NUTS `CNTR_CODE` via `COUNTRY_MAP`.
6. Writes `data/raw/ceer/saidi_ceer7.csv`.

**Why page 242 specifically?**

The table-of-contents entry in the PDF (pages 9–13) lists:
> TABLE A 3: Unplanned interruptions excluding exceptional events, SAIDI
> (minutes per customer per year) ........ 239

Page 239 in the printed report corresponds to PDF page 242 (3-page header offset).
The script does not hard-code this offset — it scans a window and matches on
the text marker, so it is robust to minor version differences.

**Number format note:**

Some values in the PDF use English thousands separators: `3,939.60` (Kosovo).
`parse_number()` detects whether a comma precedes a dot (thousands separator) or
appears alone (decimal separator), and normalises accordingly.

**Run:**
```bash
.venv/bin/python3 scripts/fetch_ceer.py           # extract
.venv/bin/python3 scripts/fetch_ceer.py --force   # re-download PDF
.venv/bin/python3 scripts/fetch_ceer.py --debug   # show unmapped country names
```

**Output: `data/raw/ceer/saidi_ceer7.csv`**

```
# Source      : 7th CEER-ECRB Benchmarking Report ...
# Data year   : 2018
# Table       : TABLE A 3 — Unplanned interruptions excl. exceptional events, SAIDI
#
cntr_code,country_name,saidi_without_ee
AT,Austria,25.21
DE,Germany,13.91
...
```

### 3b. Hardcoded `SAIDI_2018` dict in `build_saidi_europe.py`

Five countries are in the 6th report but **not** in TABLE A 3 of the 7th report:
Belgium, Bulgaria, Estonia, Finland, Norway. Their values are hardcoded in the
`SAIDI_2018` dict and used as fallback when the CSV does not cover them.

These values were manually read from **Table 3-1, Annex A** of the 6th report.

If the 8th CEER report includes these countries in its TABLE A 3, remove their
entries from `SAIDI_2018` and they will automatically be sourced from the CSV.

---

## 4. Transform — `scripts/build_saidi_europe.py`

**What it does:**

1. Starts with `SAIDI_2018` dict (6th report) as the base — 27 countries.
2. If `--csv` is provided, loads `saidi_ceer7.csv` and **overrides** any matching
   country codes (7th report takes priority) and **adds** any new country codes.
   Result: 28 CSV entries merged over 27 hardcoded entries.
3. Builds a `saidi_records` dict: each entry stores both the value and which
   source report it came from. This provenance is written to the GeoJSON as
   `saidi_source`.
4. Downloads (or uses cached) Eurostat GISCO NUTS-0 GeoJSON.
5. Joins SAIDI records to NUTS features by `CNTR_CODE` → outputs one
   `Feature` per NUTS-0 country (37 total, 31 with data).

**Merge logic:**

```
saidi_records = {from 6th report dict}
if CSV provided:
    for each row in CSV:
        saidi_records[code] = {value, source="7th report"}  ← overrides 6th
```

Countries in both sources: the 7th report value is used. The 7th report has
revised some 2018 figures upward compared to the 6th report (e.g. Austria:
6th = 35.3 min, 7th = 25.2 min). This is expected — CEER updates historical
series as countries revise their submissions.

**Run:**

```bash
# Without CSV — 6th report only (27 countries, no venv needed)
python3 scripts/build_saidi_europe.py

# With CSV — 7th + 6th merged (31 countries)
python3 scripts/build_saidi_europe.py --csv data/raw/ceer/saidi_ceer7.csv

# Force re-download of NUTS boundaries
python3 scripts/build_saidi_europe.py --csv data/raw/ceer/saidi_ceer7.csv --force
```

---

## 5. Country coverage

| NUTS code | Country | SAIDI (min) | Source | Note |
|---|---|---|---|---|
| AT | Austria | 25.21 | CEER 7th, TABLE A 3 | |
| BA | Bosnia and Herzegovina | 293.82 | CEER 7th, TABLE A 3 | not in 6th report |
| BE | Belgium | 16.8 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| BG | Bulgaria | 350.0 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| CH | Switzerland | 14.0 | CEER 7th, TABLE A 3 | |
| CY | Cyprus | 36.0 | CEER 7th, TABLE A 3 | not in 6th report |
| CZ | Czech Republic | 77.67 | CEER 7th, TABLE A 3 | |
| DE | Germany | 13.91 | CEER 7th, TABLE A 3 | BNetzA 2024 gives 12.8 for 2022 |
| DK | Denmark | 17.3 | CEER 7th, TABLE A 3 | |
| EE | Estonia | 112.5 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| EL | Greece | 118.77 | CEER 7th, TABLE A 3 | NUTS code EL ≠ ISO GR |
| ES | Spain | 59.4 | CEER 7th, TABLE A 3 | |
| FI | Finland | 119.8 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| FR | France | 50.78 | CEER 7th, TABLE A 3 | |
| HR | Croatia | 100.46 | CEER 7th, TABLE A 3 | |
| HU | Hungary | 60.07 | CEER 7th, TABLE A 3 | |
| IE | Ireland | 97.43 | CEER 7th, TABLE A 3 | |
| IT | Italy | 50.3 | CEER 7th, TABLE A 3 | |
| LT | Lithuania | 42.12 | CEER 7th, TABLE A 3 | |
| LU | Luxembourg | 23.8 | CEER 7th, TABLE A 3 | |
| LV | Latvia | 102.0 | CEER 7th, TABLE A 3 | |
| MD | Moldova | 217.0 | CEER 7th, TABLE A 3 | not in NUTS → no geometry |
| ME | Montenegro | 1646.75 | CEER 7th, TABLE A 3 | |
| NL | Netherlands | 23.4 | CEER 6th, Table 3-1 | in 7th Table 1 (HV only), not TABLE A 3 |
| NO | Norway | 16.7 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| PL | Poland | 138.67 | CEER 7th, TABLE A 3 | |
| PT | Portugal | 80.98 | CEER 7th, TABLE A 3 | |
| RO | Romania | 224.14 | CEER 7th, TABLE A 3 | |
| RS | Serbia | 357.77 | CEER 7th, TABLE A 3 | not in 6th report |
| SE | Sweden | 126.5 | CEER 7th, TABLE A 3 | |
| SI | Slovenia | 53.24 | CEER 7th, TABLE A 3 | |
| SK | Slovakia | 60.0 | CEER 6th, Table 3-1 | absent from 7th TABLE A 3 |
| UA | Ukraine | 692.87 | CEER 7th, TABLE A 3 | not EU; no NUTS geometry |
| UK | Great Britain | 39.64 | CEER 7th, TABLE A 3 | post-Brexit still in NUTS 2021 |
| XK | Kosovo | 3939.6 | CEER 7th, TABLE A 3 | disputed territory; no NUTS geometry |

**Without SAIDI data** (not covered by CEER): AL, IS, LI, MK, MT, TR

> **Georgia** (GE, SAIDI 21.4 in 2018) is in TABLE A 3 but has no NUTS-0 geometry
> (Georgia is not covered by Eurostat GISCO NUTS). It is logged as unmapped during
> extraction and omitted from the output.

**Countries in 7th report TABLE A 3 but not in 6th report:** BA, CY, GE\*, ME, RS
**Countries in 6th report but not in 7th TABLE A 3:** BE, BG, EE, FI, NL\*\*, NO, SK

\* Georgia omitted — no NUTS geometry
\*\* Netherlands appears in TABLE A 3's second table (HV/EHV level only, not whole-system)

---

## 6. Known data issues

### SAIDI value differences between 6th and 7th reports (same data year 2018)

Some countries have significantly different 2018 values across the two reports.
This is because CEER allows national regulators to revise historical data in
subsequent submissions:

| Country | 6th report (2018) | 7th report TABLE A 3 (2018) | Δ |
|---|---|---|---|
| Austria (AT) | 35.3 | 25.21 | −10.1 |
| Czech Republic (CZ) | 38.0 | 77.67 | +39.7 |
| Germany (DE) | 12.2 | 13.91 | +1.7 |
| Slovakia (SK) | 60.0 | — (absent) | — |

The 7th report values are used where available (more recent, more complete).

### Germany BNetzA vs CEER

BNetzA publishes Germany's SAIDI annually. The current hardcoded `DE` value in
`SAIDI_2018` (12.2) is BNetzA's 2018 figure. The 7th CEER TABLE A 3 gives 13.91
for Germany in 2018 — a small discrepancy, likely due to different methodologies
(BNetzA covers MV/LV; CEER may include transmission). The 7th report value (13.91)
is used in the merged output since it takes priority.

---

## 7. Output fields (GeoJSON properties)

Each feature in `saidi_europe_2018.geojson` carries:

| Field | Example | Description |
|---|---|---|
| `cntr_code` | `"FR"` | NUTS-0 country code |
| `cntr_name` | `"France"` | Latin name from NUTS dataset |
| `nuts_id` | `"FR"` | NUTS ID at level 0 |
| `saidi_without_ee` | `50.78` | SAIDI excl. exceptional events (min/year); `null` if no data |
| `saidi_source` | `"CEER 7th report (Apr 2024), TABLE A 3"` | Provenance of the value; `null` if no data |
| `data_year` | `2018` | Year the statistic refers to |
| `has_data` | `true` | Quick filter for choropleth |
| `ceer_reports` | `"6th CEER (Feb 2020) + 7th CEER (Apr 2024)…"` | Combined citation |
| `source_url_ceer6` | `"https://…"` | PDF link — 6th CEER report |
| `source_url_ceer7` | `"https://…"` | PDF link — 7th CEER report |
| `geometry_source` | `"Eurostat GISCO — NUTS 2021…"` | Geometry citation |
| `geometry_source_url` | `"https://…"` | GISCO download URL |

---

## 8. How to add a new CEER report

Reports are published roughly every 4 years (6th: Feb 2020, 7th: Apr 2024).
The 8th edition is expected around **2028** and will likely cover data up to ~2022–2024.

When the 8th CEER report is published:

1. **Find the PDF URL** on <https://www.ceer.eu/> and update `CEER7_URL` in
   `Makefile` and `REPORT["pdf_url"]` in `scripts/fetch_ceer.py`.

2. **Check which table to use.** Open the PDF, go to the list of tables
   (pages 9–13), and look for the equivalent of TABLE A 3:
   "Unplanned interruptions excluding exceptional events, SAIDI". Note its page.
   Update the scan window in `extract_table_a3()` if needed.

3. **Check the most recent data year.** Find the column headers in that table.
   Update `REPORT["data_year"]` and `REPORT_META["data_year"]` if the series
   now extends beyond 2018.

4. **Run the pipeline:**
   ```bash
   make force
   ```

5. **Check for unmapped country names:**
   ```bash
   .venv/bin/python3 scripts/fetch_ceer.py --debug
   ```
   Add any new country names to `COUNTRY_MAP` in `fetch_ceer.py`.

6. **Update the country coverage table** in this file (§5).

7. **Update the fallback dict** `SAIDI_2018` in `build_saidi_europe.py` if any
   previously absent countries now appear in the new TABLE A 3 (remove their
   hardcoded entries to let the CSV take over).
