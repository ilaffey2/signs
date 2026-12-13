#!/usr/bin/env python3
"""Collect Mapillary traffic-sign map features for a bounded city slice.

Respects rate limits via REQUEST_GAP_SEC and MAX_TILES_PER_RUN.
Requires MAPILLARY_ACCESS_TOKEN. Without it, exits with a clear message —
use scripts/generate_fixtures.py for the labeled sample dataset instead.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def token() -> str | None:
    return os.environ.get("MAPILLARY_ACCESS_TOKEN") or os.environ.get("MAPILLARY_TOKEN")


def main() -> int:
    access = token()
    if not access:
        print(
            "MAPILLARY_ACCESS_TOKEN is not set.\n"
            "Ian: create a free Mapillary developer token and add it as app secret\n"
            "MAPILLARY_ACCESS_TOKEN (Apps → App Secrets). Until then, the web app\n"
            "runs on the labeled fixture at data/detroit-pilot/ (see FIXTURE.md).",
            file=sys.stderr,
        )
        return 2

    import requests

    from config import (
        BBOXES,
        DEFAULT_FEATURE_LIMIT,
        GRAPH,
        MAX_TILES_PER_RUN,
        REQUEST_GAP_SEC,
        TILES,
        color_for_object_value,
        tiles_covering_bbox,
    )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", default="detroit-downtown", choices=sorted(BBOXES))
    parser.add_argument("--limit", type=int, default=DEFAULT_FEATURE_LIMIT)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "data" / "detroit-pilot" / "features.json",
    )
    args = parser.parse_args()

    def get_json(url: str, params: dict | None = None) -> dict:
        time.sleep(REQUEST_GAP_SEC)
        r = requests.get(url, params=params, timeout=60)
        r.raise_for_status()
        return r.json()

    def fetch_tile_features(z: int, x: int, y: int) -> list[dict]:
        import mapbox_vector_tile

        url = f"{TILES}/{z}/{x}/{y}"
        time.sleep(REQUEST_GAP_SEC)
        r = requests.get(url, params={"access_token": access}, timeout=60)
        if r.status_code == 404:
            return []
        r.raise_for_status()
        decoded = mapbox_vector_tile.decode(r.content)
        layer = decoded.get("traffic_sign") or {}
        out = []
        for feat in layer.get("features", []):
            props = feat.get("properties") or {}
            geom = feat.get("geometry") or {}
            out.append(
                {
                    "id": str(props.get("id")),
                    "object_value": props.get("value"),
                    "first_seen_at": props.get("first_seen_at"),
                    "last_seen_at": props.get("last_seen_at"),
                    "_tile": {"z": z, "x": x, "y": y},
                    "_mvt_coords": geom.get("coordinates"),
                }
            )
        return out

    def enrich_feature(fid: str) -> dict:
        fields = ",".join(
            [
                "id",
                "geometry",
                "object_value",
                "object_type",
                "first_seen_at",
                "last_seen_at",
                "images",
                "images.captured_at",
                "images.thumb_1024_url",
                "images.thumb_2048_url",
                "images.compass_angle",
                "images.creator",
                "images.width",
                "images.height",
            ]
        )
        return get_json(
            f"{GRAPH}/{fid}",
            {"access_token": access, "fields": fields},
        )

    bbox = BBOXES[args.bbox]
    tiles = tiles_covering_bbox(bbox)[:MAX_TILES_PER_RUN]
    print(f"Collecting {bbox['label']}: {len(tiles)} z14 tiles (cap {MAX_TILES_PER_RUN})")

    seen: dict[str, dict] = {}
    for z, x, y in tiles:
        for feat in fetch_tile_features(z, x, y):
            if feat["id"] and feat["id"] not in seen:
                seen[feat["id"]] = feat
        if len(seen) >= args.limit * 2:
            break

    ids = list(seen.keys())[: args.limit]
    print(f"Enriching {len(ids)} map features…")
    records = []
    for i, fid in enumerate(ids):
        try:
            raw = enrich_feature(fid)
        except requests.HTTPError as e:
            print(f"  skip {fid}: {e}", file=sys.stderr)
            continue
        geom = raw.get("geometry") or {}
        lon, lat = (geom.get("coordinates") or [None, None])[:2]
        images = ((raw.get("images") or {}).get("data")) or []
        primary = images[0] if images else {}
        creator = primary.get("creator") or {}
        if isinstance(creator, dict):
            creator_name = creator.get("username") or creator.get("id") or "Mapillary contributor"
        else:
            creator_name = str(creator) if creator else "Mapillary contributor"
        object_value = raw.get("object_value") or seen[fid].get("object_value") or "unknown"
        image_ids = [img.get("id") for img in images if img.get("id")]
        records.append(
            {
                "id": str(raw.get("id", fid)),
                "city": bbox["city"],
                "slice": args.bbox,
                "object_value": object_value,
                "sign_type": object_value.split("--")[0] if object_value else "unknown",
                "color": color_for_object_value(object_value),
                "lon": lon,
                "lat": lat,
                "first_seen_at": raw.get("first_seen_at"),
                "last_seen_at": raw.get("last_seen_at"),
                "image_id": primary.get("id"),
                "image_ids": image_ids[:8],
                "thumb_url": primary.get("thumb_2048_url") or primary.get("thumb_1024_url"),
                "captured_at": primary.get("captured_at"),
                "creator": creator_name,
                "license": "CC BY-SA",
                "source": "Mapillary",
                "source_url": f"https://www.mapillary.com/app/?pKey={primary.get('id')}"
                if primary.get("id")
                else "https://www.mapillary.com/",
                "attribution": f"© {creator_name} / Mapillary, CC BY-SA (cropped)",
            }
        )
        if (i + 1) % 25 == 0:
            print(f"  {i + 1}/{len(ids)}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "meta": {
            "city": bbox["city"],
            "bbox": bbox,
            "count": len(records),
            "source": "Mapillary",
            "license": "CC BY-SA",
            "fixture": False,
            "claim": "Signs observed on mapped streets (Mapillary detections), not a complete inventory.",
        },
        "features": records,
    }
    args.out.write_text(json.dumps(payload, indent=2))
    print(f"Wrote {len(records)} features → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
