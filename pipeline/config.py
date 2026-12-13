"""Pilot geography and Mapillary endpoints for A City Is Its Signs."""

from __future__ import annotations

# Downtown Detroit slice — well under Mapillary's 0.01 sq deg bbox search limit.
# Campus Martius / Woodward / riverfront (~0.04° × 0.04° ≈ 0.0016 sq deg).
BBOXES = {
    "detroit-downtown": {
        "west": -83.065,
        "south": 42.318,
        "east": -83.025,
        "north": 42.355,
        "city": "Detroit",
        "label": "Detroit downtown (Campus Martius / Woodward / river)",
    },
    # Placeholder for Seattle calibration twin (not collected in this pilot pass).
    "seattle-downtown": {
        "west": -122.345,
        "south": 47.600,
        "east": -122.325,
        "north": 47.620,
        "city": "Seattle",
        "label": "Seattle downtown (calibration twin)",
    },
}

GRAPH = "https://graph.mapillary.com"
TILES = "https://tiles.mapillary.com/maps/vtp/mly_map_feature_traffic_sign/2"

# z14 only for traffic-sign map features (Mapillary docs).
TILE_ZOOM = 14

# Polite defaults well under entity 60k/min and tiles 50k/day.
REQUEST_GAP_SEC = 0.12
MAX_TILES_PER_RUN = 64
DEFAULT_FEATURE_LIMIT = 400

# Dominant color buckets used by the spectrum view (MUTCD-ish).
COLOR_FROM_CLASS_PREFIX = {
    "regulatory--stop": "red",
    "regulatory--yield": "red",
    "regulatory--no-": "red",
    "regulatory--do-not": "red",
    "regulatory--wrong-way": "red",
    "regulatory--one-way": "black",
    "regulatory--maximum-speed": "white",
    "regulatory--speed": "white",
    "regulatory--parking": "white",
    "regulatory--no-parking": "red",
    "regulatory--no-stopping": "red",
    "warning--": "yellow",
    "information--": "blue",
    "complementary--": "white",
    "guidance--": "green",
    "guide--": "green",
}


def color_for_object_value(value: str) -> str:
    v = (value or "").lower()
    for prefix, color in COLOR_FROM_CLASS_PREFIX.items():
        if v.startswith(prefix) or prefix.rstrip("-") in v:
            return color
    if "stop" in v:
        return "red"
    if "warning" in v or "curve" in v or "pedestrian" in v:
        return "yellow"
    if "guide" in v or "street-name" in v or "destination" in v:
        return "green"
    if "information" in v or "parking" in v and "no-" not in v:
        return "blue" if "information" in v else "white"
    if "school" in v:
        return "yellow"
    return "other"


def lonlat_to_tile(lon: float, lat: float, z: int) -> tuple[int, int]:
    import math

    n = 2**z
    x = int((lon + 180.0) / 360.0 * n)
    lat_rad = math.radians(lat)
    y = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return x, y


def tiles_covering_bbox(bbox: dict, z: int = TILE_ZOOM) -> list[tuple[int, int, int]]:
    x0, y1 = lonlat_to_tile(bbox["west"], bbox["south"], z)
    x1, y0 = lonlat_to_tile(bbox["east"], bbox["north"], z)
    tiles = []
    for x in range(min(x0, x1), max(x0, x1) + 1):
        for y in range(min(y0, y1), max(y0, y1) + 1):
            tiles.append((z, x, y))
    return tiles
