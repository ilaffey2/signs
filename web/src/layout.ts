import type { Sign, SignsPayload, ViewMode } from "./types";

const COLOR_ORDER = ["red", "yellow", "green", "blue", "white", "black", "other"];

export type Placed = Sign & { x: number; y: number; size: number };

/** Consistent face size — geo stays small so streets can emerge; spectrum denser. */
export const FACE_SIZE_GEO = 42;
export const FACE_SIZE_SPECTRUM = 58;

function dataExtent(signs: Sign[]) {
  const lons = signs.map((s) => s.lon);
  const lats = signs.map((s) => s.lat);
  const west = Math.min(...lons);
  const east = Math.max(...lons);
  const south = Math.min(...lats);
  const north = Math.max(...lats);
  const padLon = Math.max((east - west) * 0.06, 0.0003);
  const padLat = Math.max((north - south) * 0.06, 0.00025);
  return {
    west: west - padLon,
    east: east + padLon,
    south: south - padLat,
    north: north + padLat,
  };
}

/** Soft collision relax — keeps geographic order, eases piles into readable rhythm. */
function relax(placed: Placed[], minDist: number, iterations = 28): Placed[] {
  const pts = placed.map((p) => ({ ...p }));
  for (let iter = 0; iter < iterations; iter++) {
    for (let i = 0; i < pts.length; i++) {
      for (let j = i + 1; j < pts.length; j++) {
        const a = pts[i];
        const b = pts[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        const dist = Math.hypot(dx, dy) || 0.01;
        if (dist >= minDist) continue;
        const push = ((minDist - dist) / dist) * 0.5;
        dx *= push;
        dy *= push;
        a.x -= dx;
        a.y -= dy;
        b.x += dx;
        b.y += dy;
      }
    }
  }
  return pts;
}

export function placeSigns(
  payload: SignsPayload,
  mode: ViewMode,
  width: number,
  height: number,
): Placed[] {
  const padX = Math.min(88, width * 0.07);
  const padY = Math.min(100, height * 0.1);
  const innerW = Math.max(120, width - padX * 2);
  const innerH = Math.max(120, height - padY * 2);

  if (mode === "geo") {
    const extent = dataExtent(payload.signs);
    const spanLon = extent.east - extent.west || 1;
    const spanLat = extent.north - extent.south || 1;
    const geoAspect = spanLon / spanLat;
    const frameAspect = innerW / innerH;
    let drawW = innerW;
    let drawH = innerH;
    let ox = 0;
    let oy = 0;
    if (geoAspect > frameAspect) {
      drawH = innerW / geoAspect;
      oy = (innerH - drawH) / 2;
    } else {
      drawW = innerH * geoAspect;
      ox = (innerW - drawW) / 2;
    }

    const size = FACE_SIZE_GEO;
    const raw = payload.signs.map((s) => {
      const nx = (s.lon - extent.west) / spanLon;
      const ny = 1 - (s.lat - extent.south) / spanLat;
      return {
        ...s,
        x: padX + ox + nx * drawW,
        y: padY + oy + ny * drawH,
        size,
      };
    });
    return relax(raw, size * 0.92);
  }

  const sorted = [...payload.signs].sort((a, b) => {
    const ca = COLOR_ORDER.indexOf(a.color);
    const cb = COLOR_ORDER.indexOf(b.color);
    if (ca !== cb) return ca - cb;
    return a.object_value.localeCompare(b.object_value);
  });

  const n = sorted.length;
  const aspect = innerW / innerH;
  const cols = Math.max(8, Math.ceil(Math.sqrt(n * aspect)));
  const rows = Math.ceil(n / cols);
  // Center a short final row
  const cellW = innerW / cols;
  const cellH = innerH / Math.max(rows, 1);
  const face = Math.min(FACE_SIZE_SPECTRUM, cellW * 0.86, cellH * 0.86);

  return sorted.map((s, i) => {
    const row = Math.floor(i / cols);
    const indexInRow = i % cols;
    const rowCount = row === rows - 1 ? n - row * cols : cols;
    const rowOffset = ((cols - rowCount) * cellW) / 2;
    const wobbleX = Math.sin(row * 0.55 + indexInRow * 0.31) * cellW * 0.05;
    const wobbleY = Math.cos(indexInRow * 0.48 + row * 0.2) * cellH * 0.04;
    return {
      ...s,
      x: padX + rowOffset + indexInRow * cellW + cellW / 2 + wobbleX,
      y: padY + row * cellH + cellH / 2 + wobbleY,
      size: face,
    };
  });
}

export function prettyType(sign: Sign): string {
  if (sign.label) return sign.label;
  const parts = sign.object_value.split("--").filter(Boolean);
  if (parts.length >= 2) {
    return parts[1].replace(/-/g, " ");
  }
  return sign.sign_type;
}
