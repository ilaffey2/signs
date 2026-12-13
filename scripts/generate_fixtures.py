#!/usr/bin/env python3
"""Generate a clearly labeled FIXTURE sample for the Detroit downtown pilot.

Synthetic sign-face crops (not Mapillary imagery) with plausible downtown
coordinates, types, and colors so the web prototype works without an API token.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "detroit-pilot"
WEB = ROOT / "web" / "public" / "data" / "detroit-pilot"

# Campus Martius / Woodward corridor
WEST, SOUTH, EAST, NORTH = -83.055, 42.325, -83.035, 42.345

# (object_value, short_label, face_color, text_color, shape)
SIGN_SPECS = [
    ("regulatory--stop--g1", "STOP", "#C8102E", "#FFFFFF", "octagon"),
    ("regulatory--yield--g1", "YIELD", "#C8102E", "#FFFFFF", "triangle"),
    ("regulatory--maximum-speed-limit-25--g1", "25", "#FFFFFF", "#111111", "rect"),
    ("regulatory--maximum-speed-limit-30--g1", "30", "#FFFFFF", "#111111", "rect"),
    ("regulatory--maximum-speed-limit-35--g1", "35", "#FFFFFF", "#111111", "rect"),
    ("regulatory--one-way-left--g1", "ONE WAY", "#111111", "#FFFFFF", "rect"),
    ("regulatory--one-way-right--g1", "ONE WAY", "#111111", "#FFFFFF", "rect"),
    ("regulatory--no-left-turn--g1", "NO LEFT", "#FFFFFF", "#C8102E", "rect"),
    ("regulatory--no-right-turn--g1", "NO RIGHT", "#FFFFFF", "#C8102E", "rect"),
    ("regulatory--no-u-turn--g1", "NO U", "#FFFFFF", "#C8102E", "rect"),
    ("regulatory--do-not-enter--g1", "DO NOT ENTER", "#C8102E", "#FFFFFF", "circle"),
    ("regulatory--no-parking--g1", "NO PARKING", "#FFFFFF", "#C8102E", "rect"),
    ("regulatory--parking--g1", "P", "#1B4F9C", "#FFFFFF", "rect"),
    ("warning--pedestrians--g1", "PED", "#F6D32D", "#111111", "diamond"),
    ("warning--signal-ahead--g1", "SIGNAL", "#F6D32D", "#111111", "diamond"),
    ("warning--curve-left--g1", "CURVE", "#F6D32D", "#111111", "diamond"),
    ("warning--curve-right--g1", "CURVE", "#F6D32D", "#111111", "diamond"),
    ("warning--road-works--g1", "WORK", "#F6D32D", "#111111", "diamond"),
    ("warning--school-zone--g1", "SCHOOL", "#F6D32D", "#111111", "pentagon"),
    ("guide--street-name--g1", "WOODWARD", "#2F6B3A", "#FFFFFF", "blade"),
    ("guide--street-name--g1", "MICHIGAN", "#2F6B3A", "#FFFFFF", "blade"),
    ("guide--street-name--g1", "GRATIOT", "#2F6B3A", "#FFFFFF", "blade"),
    ("guide--street-name--g1", "JEFFERSON", "#2F6B3A", "#FFFFFF", "blade"),
    ("information--parking--g1", "PARKING", "#1B4F9C", "#FFFFFF", "rect"),
    ("information--airport--g1", "AIRPORT", "#1B4F9C", "#FFFFFF", "rect"),
    ("complementary--distance--g1", "500 FT", "#FFFFFF", "#111111", "rect"),
]

COLOR_MAP = {
    "#C8102E": "red",
    "#F6D32D": "yellow",
    "#2F6B3A": "green",
    "#1B4F9C": "blue",
    "#FFFFFF": "white",
    "#111111": "black",
}


def font(size: int):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
    ):
        p = Path(path)
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                pass
    return ImageFont.load_default()


def draw_sign(spec: tuple, size: int = 200) -> Image.Image:
    value, label, face, text, shape = spec
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = 10
    f = font(28 if len(label) < 8 else 18)

    if shape == "octagon":
        cx = cy = size / 2
        r = size / 2 - m
        pts = []
        for i in range(8):
            a = math.radians(22.5 + i * 45)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=face, outline="#FFFFFF", width=6)
    elif shape == "triangle":
        d.polygon(
            [(size / 2, m), (size - m, size - m), (m, size - m)],
            fill=face,
            outline="#FFFFFF",
            width=4,
        )
    elif shape == "diamond":
        d.polygon(
            [(size / 2, m), (size - m, size / 2), (size / 2, size - m), (m, size / 2)],
            fill=face,
            outline="#111111",
            width=3,
        )
    elif shape == "circle":
        d.ellipse([m, m, size - m, size - m], fill=face, outline="#FFFFFF", width=10)
        d.ellipse([m + 18, m + 18, size - m - 18, size - m - 18], outline="#FFFFFF", width=4)
    elif shape == "pentagon":
        cx = cy = size / 2
        r = size / 2 - m
        pts = []
        for i in range(5):
            a = math.radians(-90 + i * 72)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=face, outline="#111111", width=3)
    elif shape == "blade":
        d.rounded_rectangle([m, size * 0.35, size - m, size * 0.65], radius=4, fill=face)
    else:
        d.rounded_rectangle([m, m, size - m, size - m], radius=8, fill=face, outline="#111111", width=3)
        if face == "#FFFFFF":
            d.rounded_rectangle([m + 6, m + 6, size - m - 6, size - m - 6], radius=4, outline="#C8102E", width=4)

    # Label
    bbox = d.textbbox((0, 0), label, font=f)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((size - tw) / 2, (size - th) / 2 - 2), label, fill=text, font=f)
    # Flatten onto slight warm white for “photo” feel
    bg = Image.new("RGB", (size, size), (248, 248, 246))
    bg.paste(img, mask=img.split()[-1])
    return bg


def main() -> None:
    rng = random.Random(42)
    crops = OUT / "crops"
    crops.mkdir(parents=True, exist_ok=True)

    signs = []
    n = 48  # small sample dataset
    for i in range(n):
        spec = SIGN_SPECS[i % len(SIGN_SPECS)]
        value, label, face, _text, _shape = spec
        # Soft geographic clustering along Woodward (N–S) with lateral jitter
        t = i / max(n - 1, 1)
        lon = WEST + (EAST - WEST) * (0.35 + 0.3 * math.sin(t * math.pi) + rng.uniform(-0.08, 0.08))
        lat = SOUTH + (NORTH - SOUTH) * t + rng.uniform(-0.0015, 0.0015)
        lon = min(max(lon, WEST), EAST)
        lat = min(max(lat, SOUTH), NORTH)

        fid = f"fixture-detroit-{i:03d}"
        img = draw_sign(spec, 200)
        # Slight per-image scale variation
        side = rng.randint(140, 220)
        img = img.resize((side, side), Image.Resampling.LANCZOS)
        fname = f"{fid}.jpg"
        img.save(crops / fname, "JPEG", quality=88, optimize=True)

        color = COLOR_MAP.get(face, "other")
        signs.append(
            {
                "id": fid,
                "city": "Detroit",
                "slice": "detroit-downtown",
                "object_value": value,
                "sign_type": value.split("--")[0],
                "label": label,
                "color": color,
                "lon": round(lon, 6),
                "lat": round(lat, 6),
                "crop": f"crops/{fname}",
                "crop_w": side,
                "crop_h": side,
                "creator": "FIXTURE (synthetic)",
                "license": "N/A — synthetic fixture, not Mapillary imagery",
                "source": "fixture",
                "source_url": "",
                "attribution": "Synthetic fixture for UI development — not a Mapillary image",
                "modified": False,
                "fixture": True,
            }
        )

    meta = {
        "city": "Detroit",
        "slice": "detroit-downtown",
        "bbox": {"west": WEST, "south": SOUTH, "east": EAST, "north": NORTH},
        "count": len(signs),
        "fixture": True,
        "fixture_banner": "FIXTURE DATA — synthetic sign faces, not Mapillary imagery",
        "claim": "Pilot UI sample. Replace by running pipeline/ with MAPILLARY_ACCESS_TOKEN.",
        "attribution_note": (
            "When live Mapillary crops replace this set: © contributors / Mapillary, "
            "CC BY-SA; crops are adaptations; show Mapillary logo + link."
        ),
        "license": "Synthetic fixtures: project sample. Live path: CC BY-SA (Mapillary).",
    }
    payload = {"meta": meta, "signs": signs}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "signs.json").write_text(json.dumps(payload, indent=2))
    (OUT / "FIXTURE.md").write_text(
        "# FIXTURE DATA\n\n"
        "These crops and coordinates are **synthetic**, generated for the white-canvas "
        "prototype when no Mapillary API token is available.\n\n"
        "They are **not** Mapillary imagery and must not be presented as observed signs.\n\n"
        "Replace by setting `MAPILLARY_ACCESS_TOKEN` and running:\n\n"
        "```bash\n"
        "cd pipeline && python collect_mapillary.py && python crop_signs.py\n"
        "```\n"
    )

    # Mirror into web/public
    web_crops = WEB / "crops"
    web_crops.mkdir(parents=True, exist_ok=True)
    (WEB / "signs.json").write_text(json.dumps(payload, indent=2))
    for s in signs:
        src = crops / Path(s["crop"]).name
        (web_crops / src.name).write_bytes(src.read_bytes())
    print(f"Wrote {len(signs)} fixture signs → {OUT}")


if __name__ == "__main__":
    main()
