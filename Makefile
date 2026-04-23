# Makefile — energy-failure GeoStory data pipeline
#
# ─── Quick start ───────────────────────────────────────────────────────────
#   make saidi-basic   — build GeoJSON from 6th report (no venv, stdlib only)
#   make venv          — create .venv with pdfplumber
#   make fetch-ceer    — download 7th CEER PDF + scrape TABLE A 3 → CSV
#   make saidi-full    — build GeoJSON merging 7th + 6th report (recommended)
#   make               — alias for saidi-full
#   make check         — show build status and source summary
#
# ─── Data year note ────────────────────────────────────────────────────────
#   Output: saidi_europe_2018.geojson (data year = 2018 in both reports)
#   The 7th report title says "2022" but its SAIDI series ends at 2018.
#   6th report: 27 countries | 7th report TABLE A 3: 29 countries
#
# ─── Update cadence ────────────────────────────────────────────────────────
#   When 8th CEER report is published: update CEER7_URL + re-run make fetch-ceer
#   BNetzA (DE) ~ every November: update DE row in SAIDI_2018 dict

PYTHON     := python3
VENV       := .venv
VENV_PY    := $(VENV)/bin/python3
PIP        := $(VENV)/bin/pip
SCRIPT     := scripts/build_saidi_europe.py
FETCH_CEER := scripts/fetch_ceer.py

OUT_SAIDI  := data/processed/saidi_europe_2018.geojson
CSV_CEER7  := data/raw/ceer/saidi_ceer7.csv

CEER6_URL  := https://www.ceer.eu/documents/104400/6142028/C19-EQS-62-03_Benchmarking+report+6.1_27+Feb+2020.pdf
CEER7_URL  := https://www.ceer.eu/wp-content/uploads/2024/04/7th-Benchmarking-Report-2022.pdf
BNETZA_URL := https://www.bundesnetzagentur.de/SharedDocs/Pressemitteilungen/DE/2024/20241111_SAIDI_Strom.html

.PHONY: all saidi-basic saidi-full venv fetch-ceer force check open-ceer6 open-ceer7 open-bnetza

all: saidi-full

# ─── venv ──────────────────────────────────────────────────────────────────

$(VENV)/bin/activate: requirements.txt
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip --quiet
	$(PIP) install -r requirements.txt --quiet
	@touch $(VENV)/bin/activate

venv: $(VENV)/bin/activate

# ─── Basic: 6th report only (stdlib, no venv needed) ───────────────────────────

saidi-basic: $(SCRIPT)
	$(PYTHON) $(SCRIPT)

# ─── Full: 7th report CSV merged with 6th report fallback (recommended) ─────────

$(CSV_CEER7): $(FETCH_CEER) | venv
	$(VENV_PY) $(FETCH_CEER)

fetch-ceer: $(CSV_CEER7)

$(OUT_SAIDI): $(SCRIPT) $(CSV_CEER7)
	$(PYTHON) $(SCRIPT) --csv $(CSV_CEER7)

saidi-full: $(OUT_SAIDI)

# ─── Utilities ─────────────────────────────────────────────────────────────

force:
	$(VENV_PY) $(FETCH_CEER) --force
	$(PYTHON) $(SCRIPT) --csv $(CSV_CEER7) --force

check:
	@echo "─── Build status ───────────────────────────────────────"
	@ls -lh $(OUT_SAIDI) 2>/dev/null || echo "  GeoJSON: not built — run: make saidi-basic (quick) or make (full)"
	@ls -lh $(CSV_CEER7) 2>/dev/null || echo "  CSV:     not fetched — run: make venv fetch-ceer"
	@echo ""
	@echo "─── Sources (data year: 2018) ────────────────────────"
	@echo "  6th CEER (Feb 2020) → $(CEER6_URL)"
	@echo "  7th CEER (Apr 2024) → $(CEER7_URL)"
	@echo "  Geometry : Eurostat GISCO NUTS-0 2021 (EPSG:4326)"
	@echo "  DE note  : BNetzA press release Nov 2024 → $(BNETZA_URL)"

# ─── GeoStory deployment (mapstore2-georchestra) ───────────────────────────
# Recommended workflow: create the story in the MapStore2 UI, then export
# the canonical JSON from the database for use as a template:
#
#   SELECT data FROM mapstore.gs_resource
#   WHERE category_id = (SELECT id FROM mapstore.gs_category WHERE name='GEOSTORY')
#   ORDER BY creation DESC LIMIT 1;
#
# If you need to substitute the URL placeholder into geostory.json manually:
#   sed 's|GEORCHESTRA_URL|geo.example.org|g' geostory/geostory.json
#
open-ceer6:
	open "$(CEER6_URL)"

open-ceer7:
	open "$(CEER7_URL)"

open-bnetza:
	open "$(BNETZA_URL)"
