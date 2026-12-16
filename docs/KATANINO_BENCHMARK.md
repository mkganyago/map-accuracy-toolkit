# Katanino demo, independent benchmarks and reference quality

Web Beta 8 and QGIS Beta 0.1.4 bundle the same source data and integer-count benchmark. This verifies implementation against reproducible observations; it does not certify the source reference labels or establish population sampling validity.

## Source, citation and licence

Picoli, M. (2024). *Land Use and Land Cover Mapping of Katanino Forest Reserve, Zambia (2019–2023)* (Version 1.0) [Data set]. Zenodo. [DOI: 10.5281/zenodo.11204298](https://doi.org/10.5281/zenodo.11204298). [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

The bundle contains the original `KAT_2020.tif` and `KAT_validation_samples` Shapefile components, unchanged. SYNTHIA repackaged the vector as a ZIP and derived paired/matrix CSVs, calculations and documentation. `examples/katanino/data_sources.json` records upstream MD5 checksums and local SHA256 hashes. Attribution and a licence link travel with both distributions. Reports include the dataset citation and licence when the demo populates the assessment.

## Load the demo

Online: **Classification Raster Analysis → Load Katanino 2020 demo → Extract pixel values at points → Populate current confusion matrix**. The field is `new_label`, with 1 = Forest and 2 = Non-forest. QGIS: **Classification Raster Analysis → Load Katanino 2020 demo** opens the original layers, samples them and runs the analysis.

The sampling design, reference observation dates, interpretation unit and reference independence are not established by the repository metadata. Both editions default this demo to descriptive results without population sampling intervals. Reference labels are used as supplied, without claiming independent field verification.

## Fixed numerical oracles

Containing-pixel extraction, without interpolation, retains all 190 reference points. Rows are mapped classes and columns reference classes, ordered Forest then Non-forest:

| Map / reference | Forest | Non-forest |
|---|---:|---:|
| Forest | 88 | 1 |
| Non-forest | 18 | 83 |

- Overall accuracy: 171/190 = 0.9.
- User accuracy: Forest 88/89; Non-forest 83/101.
- Producer accuracy: Forest 88/106; Non-forest 83/84.
- F1: Forest 176/195; Non-forest 166/185.
- IoU: Forest 88/107; Non-forest 83/102.
- Quantity disagreement: 17/190; allocation and exchange: 2/190 each; shift: 0.
- Kappa: 7286/9091.
- MCC: 14572 / sqrt(17978 × 17808).

`benchmark.json` stores exact fractional expectations for these and other derived metrics, calculated directly from the four integer counts rather than copied from the toolkit's numerical output. Backend and native tests use those independent expectations. Transpose checks distinguish user and producer accuracy. Separate SciPy Wilson comparisons cover every success count at sample sizes 1, 2, 5, 10, 30 and 190; those numerical comparisons do not establish interval coverage for arbitrary survey designs.

The actual Terrio WASM reader samples the original TIFF and zipped Shapefile. An independent Rasterio extraction checks all pixel values and the same matrix. A real-browser test checks Pyodide metrics, blank descriptive intervals, report attribution and checklist/project restoration. Native Qt tests exercise actual QGIS 3.4 and modern QGIS imports, masked/zero-value population counts, cancellation, common class names, sessions, map agreement and original-stratum estimation.

## Valid zero and population coverage

The source TIFF has no NoData declaration. Full-resolution counts are:

| Raw code | Pixel population |
|---|---:|
| 0 | 9,568,743 |
| 1 | 9,067,876 |
| 2 | 22,319,343 |
| Total | 40,955,962 |

Code 0 is retained as valid; its meaning is not inferred. No validation sample represents it. Native application of these three populations to the two-class benchmark is rejected. Defining a study-area mask or NoData value requires scientific justification. Counts are pixel populations, not geodesic areas, and do not establish a sampling design.

## Reference-quality checklist

Review eight items: independent labels; observation dates; consistent class definitions/code matching; interpretation unit; location/CRS; uncertain labels; missing/excluded observations; sampling design and coverage. Record dates, unit and notes; select Not checked, Checked — acceptable, Issue identified or Not applicable. Sessions/projects and reports retain these declarations. Unreviewed and unresolved items generate warnings. Completing the checklist is a record of the review, not proof of reference quality.

## Native workflow additions and remaining scope

**Match class codes** retains raw raster/reference codes while assigning common names, including many-to-one matches. **Calculate raster population sizes** scans full-resolution GDAL windows, honours source/user NoData and masks, and supports cancellation without applying partial weights. Review counts and explicitly apply only compatible weights. Original-stratum weighting retains original observation strata and accepts their separate full population sizes; optional within-stratum/block bootstrap is available. TOC, reference-location generation and PDF reporting remain available in the online edition only.

## Reproduce

From the repository root:

```
python -m unittest discover -s backend -v
npm run build:pages --prefix frontend
node scripts/test-katanino-spatial.mjs
python scripts/verify-katanino-rasterio.py
python qgis/tests_core.py
```

With the Pages build served on port 4173: `node scripts/test-katanino-browser.mjs`. Set `KATANINO_APP_URL` for another preview or the hosted app. Actual native Qt runtime checks are `qgis/tests/test_qgis.py` in a QGIS environment; CI tests QGIS 3.4.14/Python 3.6 and a current Ubuntu QGIS package. The plugin build validates Python 3.6 grammar and creates the installable ZIP and SHA256 checksum.
