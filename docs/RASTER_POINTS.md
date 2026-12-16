# Raster and reference points — online Beta

Open **Classification Raster Analysis** in the online app, or choose **Raster + reference points** from Confusion matrix. The workflow runs in a dedicated Web Worker using [Terrio](https://terrio.dev/) ([opengeos/terrio](https://github.com/opengeos/terrio)), pinned to `terrio-js` 0.12.0. Local source files are read in browser memory. The worker and WASM are loaded only when a geospatial operation is requested. The QGIS plugin is unchanged.

## Processing

1. Open a classified raster and a reference point vector. Choose the raster's class band, vector layer and reference-class field.
2. Check the original coordinate systems. Raster and per-layer vector CRS metadata are used; missing CRS must be supplied explicitly. Coordinates use conventional GIS x/y order. Terrio transforms points into the raster CRS; it does not warp or interpolate the classified map.
3. The inverse full six-parameter affine transform finds the containing full-resolution pixel, including rotated grids. Pixel indices use floor and a half-open raster footprint: left/top boundaries are inside, right/bottom boundaries outside. No coordinate clamping, bilinear interpolation or overview sampling is used.
4. Terrio reads band pixels and masks in 128×128 full-resolution windows with a bounded 64-window cache. Dataset masks and band NoData apply. An optional additional numeric NoData value can be supplied. Zero is a valid class unless declared/entered as NoData. Nonfinite or non-integer map values are excluded.
5. Each feature receives an audit status: included, outside raster, NoData/masked, missing/non-point geometry, invalid coordinate, missing/invalid reference or non-integer map value. A MultiPoint is not silently expanded and a polygon is not converted to a centroid. A projection failure stops the operation with an explicit CRS error. No records are silently deleted from the audit.
6. Map-code and reference-value crosswalks map raw values to common, case-sensitive, nonempty class names. Mapping several codes to one name combines them. The preview and paired CSV use map rows and reference columns. The matrix is square over the union of class names.
7. **Populate current confusion matrix** imports the paired CSV through the existing Python engine, retains records, sets thematic accuracy and an unweighted design, clears previous incompatible analysis settings, and calculates results. It does not infer stratification, independence or population weights from sample frequencies. Choose your real design and mapped population sizes afterward if appropriate.

Duplicate pixel locations are counted and retained as separate observations, not silently deduplicated. Assess their dependence scientifically. Cancelling terminates the geospatial worker and invalidates pending file results; both files must be reopened afterward. Browser refresh clears memory; download results first.

## Supported formats and bounds

The actual format reader is Terrio's full WASM module, not a filename-to-GeoJSON substitute. Tested end-to-end with GeoTIFF, GeoJSON, GeoPackage, zipped Shapefile, FlatGeobuf and GeoParquet. The browser reader also supports JPEG 2000, ASCII grids, KML/GPX and further formats subject to [Terrio's WASM limitations](https://terrio.dev/javascript/). Only point geometries and affine-georeferenced rasters are valid inputs. Choose categorical bands for a confusion matrix or continuous bands for TOC scores. Sidecar-dependent rasters should be exported to self-contained GeoTIFF first; a Shapefile upload must be one ZIP containing its components. Raster containers requiring separate subdataset selection are not implemented.

Limits: 150 MB per uploaded file, 100,000 vector features, 100 distinct raw map codes and reference values, and 100 final matrix classes. The matrix engine requires at least two classes, while paired CSV and audit downloads can still be useful with one. Very large compressed datasets can exceed browser/WASM memory despite a small upload size; reduce them to the relevant region first. Unsupported or corrupt files produce reader errors. GeoPackage layers are selected explicitly; each selected layer's CRS is respected. Three-dimensional points use their horizontal x/y coordinates; heights are not sampled.

## Outputs

- `map_accuracy_paired_samples.csv`: `map_class,ref_class` plus source ID, original x/y, transformed raster x/y, pixel column/row, raw map value and original reference value. Compatible with the toolkit's paired-record importer.
- `map_accuracy_matrix.csv`: labelled square count matrix, map rows and reference columns.
- `sampling_audit.csv`: one row for every source feature, including excluded features and reasons.
- `data_sources_and_processing_history.json`: reader version, source filenames/layer, selected band and reference field, CRS definitions, affine metadata, NoData override, totals and class crosswalks. Source details are retained with the populated matrix; later input changes are recorded in its processing history.

CSV exports retain numeric/string source labels. The data sources and processing history download does not contain the source raster/vector bytes; retain the originals for reproducibility.

## Public example and attribution

[SMByC / IDEAM Colombia, AcATaMa examples](https://github.com/SMByC/AcATaMa/tree/main/examples), [upstream documentation](https://smbyc.github.io/AcATaMa/install_and_example.html). Files, source YAML, GPL-3.0 licence, derivation description and hashes are in `frontend/public/examples/tinigua/`. Upstream explicitly identifies these as demonstration data, not official/real data.

The thematic raster is unmodified. The original simple-random point GeoPackage contains locations and IDs, while the published class labels reside in the YAML. The redistributed point file adds `ref_class` and `ref_label` by joining `samples.sample_id` to point `id` and resolving `label_id` through `labeling_buttons`. Original geometries and published labels are retained; labels were not sampled from the raster or generated to obtain a desired accuracy. The original configuration is included. The upstream interpretation unit is 3×3 pixels, so this single-pixel exercise does not reproduce its whole accuracy protocol.

Expected raw-code matrix for the 500-point single-pixel exercise:

| Map / reference | 1 | 2 | 5 |
|---|---:|---:|---:|
| 1 | 325 | 0 | 15 |
| 2 | 0 | 17 | 0 |
| 5 | 7 | 1 | 135 |

Codes 1/2/5 denote Stable Forest/Deforestation/Non-Stable Forest. All 500 points are included; 477 diagonal pairs give 95.4% unweighted agreement. This is a reproducible software benchmark, not an official accuracy claim. Code 3 (“No information”) would be retained as a class if present; only raster NoData 0 is automatically excluded in this example.

## Validation

`node scripts/test-spatial.mjs` exercises the actual Terrio WASM reader across six formats, band selection, mask/NoData, valid code zero, affine rotation, edge policy, reprojection, missing labels/geometries, repeated pixels, crosswalk aggregation and the full public example. It creates small synthetic software-test fixtures in `/tmp/map-spatial-tests`; these are separate from the public teaching example.

`python scripts/verify-spatial-rasterio.py` independently compares all 500 sampled values and row/column indices against Rasterio/GDAL. Install Rasterio in the development environment to run it. Both checks run in GitHub Actions.

`node scripts/test-spatial-browser.mjs` exercises actual browser WASM, example loading, four downloads, populated Python results, reprojection, a second band, stale-result clearing, CRS requirements, cancellation and mobile/desktop layout. Start a Pages preview on port 4173 first; override `SPATIAL_APP_URL` for the hosted site. Set `SPATIAL_CAPTURE=1` to refresh the tutorial image.

Terrio's LICENSE, NOTICE and third-party licences are copied into the public `third-party/terrio/` directory by `scripts/sync-terrio-notices.mjs`. The upstream source is available at https://github.com/opengeos/terrio. Example data are separately attributed and licensed in their directory. No endorsement by either project is implied.
