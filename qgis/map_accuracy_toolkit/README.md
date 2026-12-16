# Map Accuracy Toolkit for QGIS 3.4

Native companion with offline calculations and optional online basemaps to [Map Accuracy Toolkit](https://mkganyago.github.io/map-accuracy-toolkit/). **Beta 0.1.7 by SYNTHIA**. Contact: [spatial-analytics@synthia.co.za](mailto:spatial-analytics@synthia.co.za). Source is GPL-3.0-or-later; the shared scientific implementation retains its original MIT notice in COPYING-engine-MIT.

## Install

1. Download `map_accuracy_toolkit-0.1.7-beta.zip` from this project's `qgis/releases` directory. Do not unpack it.
2. In QGIS, open **Plugins → Manage and Install Plugins → Install from ZIP**.
3. Select that ZIP and install. Enable **Map Accuracy Toolkit** if needed.
4. Use **Plugins → Map Accuracy Toolkit → Map Accuracy Toolkit**, or the toolbar layers icon.
5. Use the preloaded two-class matrix and **Run analysis**. Expect 200 observations and OA 92.50%.

This package targets **QGIS 3.4 and subsequent QGIS 3 releases**, not QGIS 4. It has no dependency on a web server, browser engine, Pydantic or an API key. It does require NumPy >=1.17, SciPy >=1.3 and Matplotlib >=3.1 inside the Python environment used by QGIS.

### QGIS 3.4 and older Python distributions

QGIS 3.4 distributions differ in their Python and scientific library versions. In QGIS's Python Console inspect `import sys; print(sys.version); print(sys.prefix)`. If dependencies are missing, use the shell/environment supplied with that QGIS distribution (for example the OSGeo4W shell on Windows). Installing packages into an unrelated system Python will not help.

For a **Python 3.6** QGIS environment with pip available, compatible versions are:

```
python3 -m pip install --user numpy==1.19.5 scipy==1.5.4 matplotlib==3.3.4
```

For newer Python environments, install compatible NumPy, SciPy and Matplotlib versions through that QGIS distribution's package manager or Python environment. The plugin never downloads or installs Python packages automatically. Restart QGIS after dependency changes. If your distribution manages these libraries itself, use its supported package-installation method instead of overwriting managed packages.

## Native screenshots

Captured during real QGIS 3.4.14 runtime tests:

![Native data workspace](help/native-input.png)

![Native metrics and information buttons](help/native-metrics.png)

![Native figure preview](help/native-figures.png)

## Inputs and controls

- **Manual matrix:** edit Class, Population weight and count cells. Add/remove classes or transpose an unweighted matrix. At least two classes are required. Removing a class excludes its row/column and resets weighting. No weighted merge is provided in this first plugin release.
- **CSV:** import labelled square count matrices or observation records with `map_class,ref_class`, optionally `model_b,block_id`. Optional model/block values must be complete or entirely omitted. Files are parsed without assertions, including when Python is optimised.
- **QGIS attributes:** choose a vector/table layer and mapped/reference fields. Optional model-B/block fields and selected-feature filtering are available. Missing map/reference/model-B values are skipped and counted. Missing values in an explicitly selected block field are rejected.
- **Classification Raster Analysis:** choose a single-point reference layer with numeric class codes, a classified raster and band. Coordinates are transformed from point CRS to raster CRS. The original cell is sampled without interpolation; NoData, empty and outside points are skipped and counted. Non-integer raster values and multipart points are rejected. Use **Match class codes** before sampling to give equivalent raster/reference codes the same common name. Raw codes are retained and several codes may share one name. Export the resulting paired CSV for the web toolkit. This operation creates model-A pairs only.
- **Population weights:** retain raw sample counts and supply mapped class population areas/pixel counts separately for stratified analysis. Total area scales adjusted class proportions; units are supplied separately. Source layers are not edited.

## Outputs

- Metrics with per-row information buttons, formulas and methodological references; select the metrics retained in tables/CSV/HTML.
- All web-toolkit accuracy/disagreement/temporal figure types, plus palette, dimensions, font and focus selection; PNG/JPEG at 300 dpi.
- Neyman/equal/proportional sample allocation with editable anticipated class accuracies.
- Unweighted paired-model comparison and individual-record or spatial-block percentile bootstrap; exact McNemar remains an independent-pairs test.
- CSV/JSON/HTML reports, original count-matrix export, and session JSON save/restore including input records, units and import audit. Editing counts/class labels clears retained paired records; changing only weights/design/area preserves pairing.
- Offline tutorial and references; the optional browser tutorial link needs internet. All calculations and data processing remain local.

Long calculations run in QGIS tasks. Cancel is checked before and after each scientific operation; a currently running bootstrap or plot finishes its current operation before cancellation takes effect. Unloading the plugin cancels/ignores outstanding callbacks. QGIS layer reads occur on the main thread; large reference layers may take time to import.

## Scientific limits

Same core formulas as the web toolkit. Rows are map/T1 labels and columns reference/T2. Wilson intervals for unweighted OA/UA/PA, stratified normal approximations, no finite-population correction, optional matrix bootstrap, and interval (not annualised) temporal intensities. Full variance expressions and caveats are in the offline guide. Population inference depends on probability sampling and suitable reference data. Two mapped dates do not independently validate change. The native plugin does not yet generate sample locations, provide TOC curves or PDF reports, compare complete rasters pixel-by-pixel, or infer reference labels from raster legends. Population counts are pixels, not geodesic land areas; equal angular pixels need not have equal physical areas.

## Development

`python3 scripts/build_qgis_plugin.py` regenerates the bundled scientific engine and metric help from the owning web/backend sources, validates Python 3.6 syntax and builds the ZIP plus SHA256 checksum. Scientific code changes must be made in `backend/engine.py` and regenerated, not edited only in the bundled copy. The build substitutes plain models, an object-oriented Agg plotting adapter and compatibility calls for old Matplotlib; formulas remain shared. Tests compare the plugin outputs to the backend and exercise real QGIS layer/raster imports and the native UI.


## Map preview and basemaps

Choose the classified raster, reference point layer, reference class field and band on **Classification Raster Analysis**, then open **Map preview**. Use **Update preview from selected layers** after changing inputs. Choose Esri.WorldImagery, Google Hybrid or OpenTopoMap; **None — native raster grid (offline)** avoids tile requests. The on-canvas **+**, **−**, **Pan**, **Inspect** and **Fit** controls navigate the map. Inspect selects a nearby preview point and displays its original ID, map value, reference label and status.

The legend follows the private raster renderer and shows agreement (teal), disagreement (red) and excluded points (grey). Up to 100 raster legend entries in a scrollable panel and the first 10,000 source features are displayed. Missing or non-point geometries cannot be drawn. This limit affects the preview only; matrix sampling still uses all selected input observations. The preview uses the saved class-code matching table; equivalent raw codes compare by their common class name.

Raster opacity and display reprojection apply to private clones, preserving source styling and the QGIS layer list. For a selected band different from the source renderer, the preview uses a grayscale stretch based on sampled display statistics. QGIS performs on-the-fly CRS transformation; calculations continue to sample the original full-resolution raster.

**Save session** retains the chosen basemap, opacity, legend setting, extent, source layer IDs, reference field and band. Reopen the same QGIS project/source layers before loading the session; the session does not embed source data or basemap tiles. Basemap imagery requires internet, reveals the visible extent to the provider and may differ in date from your reference observations. Provider credits are shown on the canvas. Definitions follow [opengeos/qgis-basemaps](https://github.com/opengeos/qgis-basemaps).

Previewing does not populate the confusion matrix. To use the selected observations in the metrics, return to Data & matrix and click **Sample raster at reference points**, then **Run analysis**.

![Native QGIS 3.4 map preview](help/native-map-preview.png)

Native runtime screenshot: AcATaMa Tinigua teaching data, SMByC / IDEAM Colombia (GPL-3.0), using the offline native-grid option. The native tests reproduce 477 agreeing and 23 disagreeing observations.

## Katanino benchmark and reference quality — Beta 0.1.5

Choose **Load Katanino 2020 demo** on Classification Raster Analysis. The plugin opens the bundled classified GeoTIFF and original validation Shapefile, selects `new_label`, matches 1 to Forest and 2 to Non-forest, samples all 190 points and calculates descriptive statistics. Rows are map classes and columns reference classes: `[[88, 1], [18, 83]]`; OA = 171/190 = 90%. Reference sampling design, dates, interpretation unit and independence are not established by the repository metadata, so population intervals are suppressed. Review these limits on **Reference quality** before interpreting an assessment.

Citation: Picoli, M. (2024). *Land Use and Land Cover Mapping of Katanino Forest Reserve, Zambia (2019–2023)* (Version 1.0) [Data set]. Zenodo. [10.5281/zenodo.11204298](https://doi.org/10.5281/zenodo.11204298). **CC BY 4.0**. Original files and attribution, licence link, source hashes, derived paired/matrix CSVs and independent numerical oracles are bundled in `examples/katanino/`. Derived exports and packaging are by SYNTHIA; original source files are unchanged.

On **Reference quality**, review independence, dates, class definitions, interpretation unit, location, uncertain labels, exclusions and sampling coverage. Save acceptable, unresolved or not-applicable status with notes and observation periods. Sessions and reports retain the checklist; unresolved/unreviewed items appear in calculation warnings. Checking a box does not prove the underlying evidence. Select descriptive results when a suitable population sampling design is not established; all population intervals and bootstrap intervals are then suppressed.

### Class matching and population sizes

1. On **Classification Raster Analysis**, choose sources and reference field. Use **Match class codes** and assign equivalent codes the same class name; source fields are unchanged. Sample again to update the matrix.
2. **Calculate raster population sizes** scans the whole full-resolution raster with GDAL windows, honours source/user NoData and masks, and counts valid integer class pixels. Cancellation leaves matrix weights unchanged. Choose **Keep counts only**, or explicitly apply counts to matrix weights after checking every positive-population class is represented. This does not change your declared sampling design.
3. Katanino contains code 0 without a NoData declaration: 9,568,743 pixels, versus 9,067,876 Forest and 22,319,343 Non-forest pixels. Code 0 has no validation observations and is retained in population counts. Applying these three counts to the two-class benchmark is blocked. Define a justified target population/NoData mask yourself; the app does not assume that 0 means background.
4. Current-map pixel counts are suitable weights only when those classes were the original sampling strata. For **Stratified by original observation field**, retain original stratum IDs in imported pairs/point fields and enter their full population sizes on Reference quality. The weighted joint table is `p_ij = sum_h (N_h / sum_h N_h) (n_hij / n_h)`. Every positive-population stratum must have observations. Optional bootstrap resampling stays within original strata, with optional spatial blocks, and supports up to 1,000 replicates. No finite-population correction is applied. TOC, location generation and PDF exports remain web-only.

## Disclaimer acceptance — Beta 0.1.5

Before first use, read the offline disclaimer and choose **I have read and accept**. Closing the pop-up leaves the toolkit unopened. Acceptance is saved in the current QGIS profile and requested again when the notice wording changes. If settings cannot be saved, acceptance lasts for the current plugin visit. The full notice is always available on the dedicated **Disclaimer** tab, in the tab selector, with **Save disclaimer text…** for an offline copy. The plugin bundles the same canonical disclaimer as the online edition.

## Small screens and display scaling — Beta 0.1.6

The plugin opens within the available screen and can be resized or maximised. The complete workspace scrolls vertically and horizontally when needed, keeping controls at their natural size. Use the outer scrollbars to reach settings, tools and Run analysis. Tables, maps, figures and reference-quality panels retain their own scrolling. The compact **Tab** selector stays visible above the scrollable workspace and lists every tab; selecting one brings its controls into view. Keyboard focus also scrolls controls into view. Qt recalculates the workspace minimum size as fonts and display scaling change.

## Tutorial and Classification Raster Analysis — Beta 0.1.7

**Tutorial** is first in the tab bar and compact tab selector. **Classification Raster Analysis** is a dedicated tab for raster/reference-point inputs, class matching, population counts and the Katanino demo. Its circled **i** button opens the detailed workflow, input requirements, sampling safeguards and dataset information in an offline pop-up. Sampling populates **Data & matrix**; all existing matrix/CSV and QGIS attribute-pair inputs remain there. The tutorial retains the complete offline guide and methodological references. The Disclaimer remains available in its dedicated tab.
