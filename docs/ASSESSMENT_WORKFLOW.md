# Complete online assessment workflow — Beta 7

The online edition adds the following tools. The native QGIS package remains a separate release; these browser additions do not imply native feature parity.

## Inspect a classified map

Open **Classification Raster Analysis**, load your raster and reference points, select the reference field and coordinate systems, then extract pixel values. The default map overlays a reprojected raster display and transformed reference points on Esri.WorldImagery. Google Hybrid and OpenTopoMap are selectable, alongside a geographic view without tiles and an offline native-grid view. Use zoom, Pan and Fit controls on the canvas, adjust raster opacity and show/hide the class and point legend. Drag to pan, filter agreement/disagreement/excluded observations and select a point to inspect raw values, reference labels, sampling status, coordinates and pixel indices. Only the preview is reprojected; original full-resolution extraction is unchanged. Rotated rasters use geolocation arrays for display reprojection. Views outside Web Mercator or crossing the date line can use the native grid. Basemap tiles require internet and disclose the visible extent to the provider. Provider attribution is shown on the map; check imagery dates and reference independence. Basemap choices, opacity, filters, selected point and geographic extent are retained in saved projects. Map display is limited to the first 10,000 filtered observations; all observations remain in the audit and calculations.

## Declare the original sampling design

On **Confusion matrix**, declare whether the sample was simple random, stratified random by current map class, stratified by original sampling strata, systematic, purposive, unknown, or a census. Supply independent reference source/date details. Unknown, purposive, systematic and census declarations suppress the toolkit's population sampling intervals; systematic designs need a suitable estimator outside this implementation.

For original sampling strata, retain stratum IDs in the paired observations and enter population sizes in consistent units. These strata may differ from the current map classes. For stratum h, estimate joint population proportion p_ij = sum_h (N_h / sum_h N_h) (n_hij / n_h). Marginal proportions, adjusted area and accuracy ratios derive from this weighted joint table. Every positive-population stratum must be sampled. The matrix must match the paired records. Optional 100–1,000 percentile bootstrap resamples operate within strata, with optional nested spatial blocks and fixed stratum populations. No finite-population correction is applied; block resampling is an approximation, not a general complex-survey estimator.

## Save and restore an assessment

Use **New**, **Open** and **Save** in the header from any page. New asks before clearing the current assessment and starts with an empty two-class matrix; Open reads an existing project ZIP.

**Save** in the header saves a ZIP with matrix inputs, paired records, sampling declarations, display settings, selected metrics, TOC data/settings, generated points, report details, and data sources and processing history. Completed analyses are recalculated when restored. Figures can be regenerated from saved settings. Optionally attach original local raster/vector files; without them, cached results remain usable but further extraction requires reopening the sources. Remote URLs are retained and reopened. Do not distribute sensitive observations or private access URLs unintentionally. ZIP input and expanded-size limits protect browser memory.

## Export a report

**Assessment report** downloads self-contained HTML or PDF with selected estimates and intervals, class results, count matrix, figures, methods, design declarations, checks, data sources and processing history, references, Beta identification and disclaimer. Add author, organisation and assessment notes before export. A report requires a current calculated matrix assessment; a current TOC analysis is included when available. Numerical undefined values are labelled explicitly. Data processing stays in the browser; the first PDF export downloads its bundled font.

## Sample continuous indices for TOC

On **Classification Raster Analysis**, change the purpose to continuous indices/probabilities, choose up to six raster bands, and extract. All selected bands must be valid at an observation. Select the reference presence class; other labelled classes become absence. Send scores to **TOC curves**. Original stratum/block IDs are retained; population sizes transfer when available. Choose the proper sampling design and score direction before calculating.

TOC supports 200–1,000 paired or within-stratum block bootstrap resamples. Bands are 95% pointwise intervals on a common diagnosed-fraction grid, not simultaneous envelopes. AUC uses percentile intervals from valid two-reference-class resamples. Very small or single-unit strata prevent valid resampling. No finite-population correction or reference-label uncertainty is included. A census receives no sampling intervals. Threshold criteria include minimum quantity difference, minimum user-defined error cost, maximum F1, IoU or overall agreement. Threshold tuning on assessment data is exploratory; validate the selected threshold on independent held-out observations. See [TOC methods](TOC.md) for definitions and source discrepancies.

## Generate reference locations

Load a categorical raster, then open **Sampling design**. Count valid full-resolution population pixels, choose simple random or class-stratified random locations, review the allocation and random seed, and generate. Selection uses seeded reservoir sampling without replacement; points lie at pixel centres. Stratum selection probability is n_h/N_h, or n/N for simple random sampling. Export GeoJSON, GeoPackage, a reference-labelling CSV and sampling design/history JSON. Reference labels start blank and must be assigned independently using field observations or suitable imagery. They can be entered in the app or edited externally before import.

Population scans are limited to 50 million pixels, with at most 10,000 generated points and 100 classes. For larger maps, zoom the map preview and select its extent as the population. This changes the target population and must be reported. Inclusion probabilities describe pixels: equal angular-size pixels do not necessarily have equal land areas.

## Windowed remote raster access

Supply an HTTP(S) raster/COG URL on **Classification Raster Analysis**. Terrio uses byte-range requests and cached windows; local 150 MB upload limits do not apply to a correctly hosted remote COG. The server must support browser CORS and HTTP Range requests; ignored Range requests are rejected. Metadata and point windows use the remote dataset. Large previews need overviews, or a smaller selected window. Population scans retain the limits above. Authentication and server availability can still prevent access.

## Verification

Run `python -m unittest discover -s backend -v`, the Pages build, `node scripts/test-spatial.mjs`, `node scripts/test-geospatial-extensions.mjs` and the independent Rasterio verifier. With a Pages preview on port 4173, run `node scripts/test-release-browser.mjs` for real browser Python, map filtering/inspection, generated sample exports, TOC uncertainty and threshold criteria, HTML/PDF exports, attached-source project restore and raster-score transfer.

Methods: Olofsson et al. (2014), DOI 10.1016/j.rse.2014.02.015; Liu & Pontius (2021), DOI 10.3390/rs13193922; Efron (1979), DOI 10.1214/aos/1176344552. Software credit: Zhen Liu's original [PyTOC](https://github.com/lazygis/pytoc) package; [Terrio](https://terrio.dev/) for geospatial I/O. The original-stratum/TOC bootstrap extensions are independent SYNTHIA implementations.

Basemap XYZ definitions follow [opengeos/qgis-basemaps](https://github.com/opengeos/qgis-basemaps/blob/main/qgis_basemaps.py). Mapping uses [Leaflet 1.9.4](https://leafletjs.com/reference-1.9.4.html). Run node scripts/test-basemap-projection.mjs for rotated-grid/alpha/coordinate checks and node scripts/test-basemap-browser.mjs with a Pages preview for real tiles, legend, controls and project restore; set BASEMAP_APP_URL for the hosted app.
