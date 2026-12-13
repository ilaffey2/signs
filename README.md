# A City Is Its Signs

An interactive web art piece: a bare white field of roadside sign photographs. The city’s streets emerge only from where the signs stand. Pilot: **Detroit**.

## What’s here

| Path | Purpose |
| --- | --- |
| `pipeline/` | Mapillary traffic-sign tile → crop pipeline (CC BY-SA) |
| `data/detroit-pilot/` | Live Mapillary crops + attribution index |
| `web/` | White-canvas piece (geo placement + color rearrange) |

## Viewing

```bash
cd web && npm install && npm run dev
```

- Drag to pan, scroll to zoom
- Click a sign for quiet attribution
- Double-click (or press Space) to rearrange by color

## Pipeline

```bash
cd pipeline
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export MAPILLARY_ACCESS_TOKEN=…   # never commit; see mapillary.com/developer
python collect_mapillary.py --bbox detroit-downtown --limit 350
python crop_signs.py --input ../data/detroit-pilot/features.json --out ../data/detroit-pilot
```

## License

Mapillary images are **CC BY-SA**. Crops are adaptations — attribute creator, source, and license. Claim language: signs *observed on mapped streets*, not a complete inventory.
