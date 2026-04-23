#!/usr/bin/env python3
"""
fetch_osm_grid.py — Download European high-voltage power grid from OpenStreetMap
via the Overpass API and save as GeoJSON files.

Fetches:
  - power lines (110 kV and above)
  - substations
  - power plants (as points/polygons)

Usage:
  python scripts/fetch_osm_grid.py --area europe    # bounding box Europe
  python scripts/fetch_osm_grid.py --area germany   # tighter bbox for Germany
  python scripts/fetch_osm_grid.py --area de        # alias for germany

Output:
  data/processed/osm_powerlines_{area}.geojson
  data/processed/osm_substations_{area}.geojson
  data/processed/osm_plants_{area}.geojson
"""

import argparse
import json
import os
import sys
import time

import requests

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

BBOXES = {
    "europe": (35.0, -11.0, 71.0, 32.0),   # south, west, north, east
    "germany": (47.2, 5.8, 55.1, 15.1),
    "de": (47.2, 5.8, 55.1, 15.1),
}

PROC_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "processed")


def build_query(bbox: tuple, element_type: str) -> str:
    s, w, n, e = bbox
    bbox_str = f"{s},{w},{n},{e}"

    if element_type == "powerlines":
        return f"""
[out:json][timeout:180][bbox:{bbox_str}];
(
  way["power"="line"]["voltage"~"^(110|220|380|400|500|750|1000)[0-9]*$"];
  way["power"="cable"]["voltage"~"^(110|220|380|400|500|750|1000)[0-9]*$"];
);
out geom;
"""
    elif element_type == "substations":
        return f"""
[out:json][timeout:120][bbox:{bbox_str}];
(
  node["power"="substation"];
  way["power"="substation"];
  relation["power"="substation"];
);
out center;
"""
    elif element_type == "plants":
        return f"""
[out:json][timeout:120][bbox:{bbox_str}];
(
  node["power"="plant"];
  way["power"="plant"];
  relation["power"="plant"];
);
out center;
"""
    else:
        raise ValueError(f"Unknown element_type: {element_type}")


def overpass_query(query: str) -> dict:
    resp = requests.post(OVERPASS_URL, data={"data": query}, timeout=300)
    resp.raise_for_status()
    return resp.json()


def osm_to_geojson_lines(elements: list) -> dict:
    features = []
    for el in elements:
        if el.get("type") != "way" or "geometry" not in el:
            continue
        coords = [[pt["lon"], pt["lat"]] for pt in el["geometry"]]
        if len(coords) < 2:
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {
                "osm_id": el.get("id"),
                **el.get("tags", {}),
            },
        })
    return {"type": "FeatureCollection", "features": features}


def osm_to_geojson_points(elements: list) -> dict:
    features = []
    for el in elements:
        if el.get("type") == "node":
            coords = [el["lon"], el["lat"]]
        elif "center" in el:
            coords = [el["center"]["lon"], el["center"]["lat"]]
        else:
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": coords},
            "properties": {
                "osm_id": el.get("id"),
                "osm_type": el.get("type"),
                **el.get("tags", {}),
            },
        })
    return {"type": "FeatureCollection", "features": features}


def main():
    parser = argparse.ArgumentParser(description="Fetch OSM power grid via Overpass API")
    parser.add_argument("--area", default="germany", choices=list(BBOXES.keys()),
                        help="Area to fetch (default: germany)")
    args = parser.parse_args()

    bbox = BBOXES[args.area]
    os.makedirs(PROC_DIR, exist_ok=True)

    tasks = [
        ("powerlines", osm_to_geojson_lines),
        ("substations", osm_to_geojson_points),
        ("plants", osm_to_geojson_points),
    ]

    for element_type, converter in tasks:
        out_path = os.path.join(PROC_DIR, f"osm_{element_type}_{args.area}.geojson")
        print(f"Fetching {element_type} for {args.area} ...", flush=True)

        query = build_query(bbox, element_type)
        try:
            data = overpass_query(query)
        except requests.HTTPError as e:
            print(f"  ERROR: {e}", file=sys.stderr)
            continue

        elements = data.get("elements", [])
        geojson = converter(elements)

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(geojson, f, ensure_ascii=False)

        print(f"  Written: {out_path} ({len(geojson['features'])} features)")

        time.sleep(5)  # be polite to Overpass API

    print("\nDone. Load GeoJSON files into GeoServer as ImageMosaic or DataStore.")


if __name__ == "__main__":
    main()
