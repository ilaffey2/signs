# Mapillary collection & crop pipeline

Bounded Detroit downtown slice (`config.BBOXES["detroit-downtown"]`), z14 traffic-sign tiles → graph enrich → detection decode → JPEG crops.

## Limits respected

- Tile requests capped (`MAX_TILES_PER_RUN`)
- `REQUEST_GAP_SEC` between HTTP calls
- Bbox area ≪ 0.01 sq deg (safe for graph search if used later)

## Token

```bash
export MAPILLARY_ACCESS_TOKEN=…   # from mapillary.com/developer
```

Without a token the scripts exit 2 and tell you to use fixtures.

## Output

- `data/detroit-pilot/features.json` — map features + attribution fields
- `data/detroit-pilot/signs.json` + `crops/` — web-ready index
- Mirrored into `web/public/data/detroit-pilot/` for the prototype
