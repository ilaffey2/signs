#!/usr/bin/env python3
"""Download contributing images and crop sign faces from Mapillary detections.

Persists crops + attribution JSON for the web app. Does not cache full panoramas
long-term beyond the crop step. Requires MAPILLARY_ACCESS_TOKEN for live runs.

Detection MVT coordinates use a bottom-left origin — Y is flipped to image space.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def token() -> str | None:
    return os.environ.get("MAPILLARY_ACCESS_TOKEN") or os.environ.get("MAPILLARY_TOKEN")


def decode_detection_bbox(
    geometry_b64: str, width: int, height: int, pad: int = 12
) -> tuple[int, int, int, int, int] | None:
    """Decode Mapillary detection MVT geometry → pixel bounding box + area.

    Returns (x0, y0, x1, y1, area_px) in the coordinate space of width×height.
    Mapillary detection tiles are bottom-left origin; flip Y into image space.
    """
    try:
        import mapbox_vector_tile
    except ImportError:
        print("mapbox-vector-tile required", file=sys.stderr)
        return None

    raw = base64.decodebytes(geometry_b64.encode("utf-8"))
    decoded = mapbox_vector_tile.decode(raw)
    layer = decoded.get("mpy-or") or next(iter(decoded.values()), None)
    if not layer:
        return None
    features = layer.get("features") or []
    if not features:
        return None
    coords = features[0].get("geometry", {}).get("coordinates")
    if not coords:
        return None
    points = []
    ring = coords[0] if coords and isinstance(coords[0][0], (list, tuple)) else coords
    for pair in ring:
        if len(pair) >= 2:
            px = pair[0] / 4096 * width
            # Flip Y: MVT bottom-left → image top-left
            py = (1.0 - pair[1] / 4096) * height
            points.append((px, py))
    if not points:
        return None
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    x0 = max(0, int(min(xs)) - pad)
    y0 = max(0, int(min(ys)) - pad)
    x1 = min(width, int(max(xs)) + pad)
    y1 = min(height, int(max(ys)) + pad)
    bw, bh = x1 - x0, y1 - y0
    if bw < 8 or bh < 8:
        return None
    return x0, y0, x1, y1, bw * bh


def main() -> int:
    access = token()
    if not access:
        print(
            "MAPILLARY_ACCESS_TOKEN missing — cannot crop live imagery.",
            file=sys.stderr,
        )
        return 2

    import requests
    from PIL import Image

    from config import GRAPH, REQUEST_GAP_SEC

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "data" / "detroit-pilot" / "features.json",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "data" / "detroit-pilot",
    )
    parser.add_argument("--max-size", type=int, default=180)
    parser.add_argument(
        "--min-side",
        type=int,
        default=48,
        help="Reject crops whose source bbox min side (in thumb pixels) is below this",
    )
    args = parser.parse_args()

    def fetch_detections(image_id: str) -> list[dict]:
        time.sleep(REQUEST_GAP_SEC)
        r = requests.get(
            f"{GRAPH}/{image_id}/detections",
            params={"access_token": access, "fields": "geometry,value,image"},
            timeout=60,
        )
        r.raise_for_status()
        return (r.json().get("data")) or []

    def fetch_image_meta(image_id: str) -> dict:
        time.sleep(REQUEST_GAP_SEC)
        r = requests.get(
            f"{GRAPH}/{image_id}",
            params={
                "access_token": access,
                "fields": "height,width,thumb_2048_url,thumb_1024_url,thumb_original_url,captured_at,creator",
            },
            timeout=60,
        )
        r.raise_for_status()
        return r.json()

    payload = json.loads(args.input.read_text())
    features = payload.get("features") or []
    crops_dir = args.out / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)
    # Clear previous crops so fixture / bad Y-flip leftovers don't linger
    for old in crops_dir.glob("*.jpg"):
        old.unlink()

    signs = []
    skipped_tiny = 0
    skipped_err = 0
    for feat in features:
        image_ids = list(feat.get("image_ids") or [])
        if feat.get("image_id") and feat["image_id"] not in image_ids:
            image_ids.insert(0, feat["image_id"])
        if not image_ids:
            skipped_err += 1
            continue

        target = (feat.get("object_value") or "").lower()
        chosen = None  # (meta, box, image_id)

        for image_id in image_ids[:6]:
            try:
                meta = fetch_image_meta(image_id)
                detections = fetch_detections(image_id)
            except requests.HTTPError as e:
                print(f"  image {image_id}: {e}", file=sys.stderr)
                continue

            width = meta.get("width") or 1024
            height = meta.get("height") or 768
            thumb = (
                meta.get("thumb_2048_url")
                or meta.get("thumb_1024_url")
                or meta.get("thumb_original_url")
            )
            if not thumb:
                continue

            matches = [
                d
                for d in detections
                if d.get("geometry")
                and (not target or (d.get("value") or "").lower() == target)
            ]
            if not matches:
                continue
            best = None
            best_area = -1
            for d in matches:
                box = decode_detection_bbox(d["geometry"], width, height)
                if box and box[4] > best_area:
                    best = box
                    best_area = box[4]
            if not best:
                continue
            # Prefer closer faces; stop early if already large enough
            if chosen is None or best_area > chosen[1][4]:
                chosen = (meta, best, image_id, thumb, width, height)
            if best_area >= (args.min_side * 3) ** 2:
                break

        if not chosen:
            skipped_err += 1
            continue

        meta, best, image_id, thumb, width, height = chosen
        time.sleep(REQUEST_GAP_SEC)
        img_r = requests.get(thumb, timeout=60)
        img_r.raise_for_status()
        img = Image.open(BytesIO(img_r.content)).convert("RGB")
        iw, ih = img.size
        x0, y0, x1, y1, _ = best
        if iw != width or ih != height:
            sx, sy = iw / width, ih / height
            x0, y0, x1, y1 = (
                int(x0 * sx),
                int(y0 * sy),
                int(x1 * sx),
                int(y1 * sy),
            )

        side = min(x1 - x0, y1 - y0)
        if side < args.min_side:
            skipped_tiny += 1
            continue

        # Square-ish pad so faces sit with a little air, then normalize scale
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        half = max(x1 - x0, y1 - y0) / 2 * 1.12
        sx0 = max(0, int(cx - half))
        sy0 = max(0, int(cy - half))
        sx1 = min(iw, int(cx + half))
        sy1 = min(ih, int(cy + half))
        crop = img.crop((sx0, sy0, sx1, sy1))
        crop.thumbnail((args.max_size, args.max_size), Image.Resampling.LANCZOS)
        if min(crop.size) < int(args.max_size * 0.65):
            target_side = int(args.max_size * 0.78)
            crop = crop.resize((target_side, target_side), Image.Resampling.LANCZOS)
        fname = f"{feat['id']}.jpg"
        crop.save(crops_dir / fname, "JPEG", quality=88, optimize=True)

        creator = meta.get("creator") or {}
        if isinstance(creator, dict):
            creator_name = (
                creator.get("username") or creator.get("id") or feat.get("creator")
            )
        else:
            creator_name = str(creator) if creator else feat.get("creator")

        signs.append(
            {
                **feat,
                "image_id": image_id,
                "creator": creator_name or feat.get("creator"),
                "attribution": f"© {creator_name or 'Mapillary contributor'} / Mapillary, CC BY-SA (cropped)",
                "source_url": f"https://www.mapillary.com/app/?pKey={image_id}",
                "crop": f"crops/{fname}",
                "crop_w": crop.size[0],
                "crop_h": crop.size[1],
                "modified": True,
            }
        )
        print(f"cropped {fname} ({crop.size[0]}×{crop.size[1]})")

    out_signs = {
        "meta": {
            **(payload.get("meta") or {}),
            "count": len(signs),
            "fixture": False,
            "attribution_note": (
                "Images © contributors / Mapillary, CC BY-SA. "
                "Crops are adaptations (modified)."
            ),
            "skipped_tiny": skipped_tiny,
            "skipped_err": skipped_err,
        },
        "signs": signs,
    }
    (args.out / "signs.json").write_text(json.dumps(out_signs, indent=2))
    web_data = ROOT / "web" / "public" / "data" / "detroit-pilot"
    web_data.mkdir(parents=True, exist_ok=True)
    (web_data / "signs.json").write_text(json.dumps(out_signs, indent=2))
    web_crops = web_data / "crops"
    if web_crops.exists():
        for old in web_crops.glob("*.jpg"):
            old.unlink()
    web_crops.mkdir(parents=True, exist_ok=True)
    for s in signs:
        src = crops_dir / Path(s["crop"]).name
        if src.exists():
            (web_crops / src.name).write_bytes(src.read_bytes())
    print(
        f"Wrote {len(signs)} crops → {args.out / 'signs.json'} "
        f"(skipped tiny={skipped_tiny} err={skipped_err})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
