"""Independent extraction and full-population counts; no toolkit engine calls."""
import json,csv
from collections import Counter
from pathlib import Path
import numpy as np
import rasterio
ROOT=Path(__file__).resolve().parents[1];folder=ROOT/'examples/katanino'
bench=json.loads((folder/'benchmark.json').read_text());points=json.loads(Path('/tmp/map-spatial-tests/katanino-results.json').read_text())
with rasterio.open(folder/'KAT_2020.tif') as src:
 values=[int(v[0]) for v in src.sample([(p['x'],p['y']) for p in points['samples']])]
 assert values==[p['map_value'] for p in points['samples']]
 counts=Counter()
 for _,window in src.block_windows(1):
  data=src.read(1,window=window,masked=True).compressed();vals,n=np.unique(data,return_counts=True)
  counts.update({str(int(v)):int(k) for v,k in zip(vals,n)})
 assert dict(counts)==bench['population_pixel_counts'],counts
 matrix=[[0,0],[0,0]]
 for p,v in zip(points['samples'],values):
  row,col=src.index(p['x'],p['y']);assert(row,col)==(p['row'],p['col'])
  matrix[v-1][int(p['ref_value'])-1]+=1
 assert matrix==bench['matrix'];assert sum(matrix[i][i] for i in range(2))/190==.9
print('Independent Rasterio/GDAL: all 190 Katanino values/indices, confusion matrix and exact full-raster counts including code 0 passed.')
