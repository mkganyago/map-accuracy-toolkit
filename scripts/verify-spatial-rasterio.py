"""Independent GDAL-backed comparison; run scripts/test-spatial.mjs first."""
import json
from pathlib import Path
import rasterio
ROOT=Path(__file__).resolve().parents[1]
r=json.loads(Path('/tmp/map-spatial-tests/terrio-example-results.json').read_text())
with rasterio.open(ROOT/'frontend/public/examples/tinigua/classified.tif') as src:
    sampled=[int(v[0]) for v in src.sample([(p['x'],p['y']) for p in r['samples']])]
    assert sampled==[p['map_value'] for p in r['samples']]
    for p in r['samples']:
        row,col=src.index(p['x'],p['y'])
        assert (row,col)==(p['row'],p['col'])
print('All 500 Terrio sampled values and pixel indices agree with independent Rasterio/GDAL.')
