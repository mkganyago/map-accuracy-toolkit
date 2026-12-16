# Map Accuracy Toolkit — Beta

by SYNTHIA

Contact: [spatial-analytics@synthia.co.za](mailto:spatial-analytics@synthia.co.za)

A warm terracotta, sand and cream research workspace for thematic map accuracy, land-cover change and sampling design.

**[Open Map Accuracy Toolkit](https://mkganyago.github.io/map-accuracy-toolkit/)**

The GitHub Pages edition runs the shared Python engine on your device with Pyodide in a web worker. NumPy, SciPy, Pydantic and Matplotlib perform the same calculations and 300 dpi exports as the local edition. No backend server or API key is required. The first visit downloads the Python runtime and scientific libraries from jsDelivr; allow time for the engine to initialise. Input records are processed in browser memory and are not uploaded. Refreshing clears the session. An internet connection is required to load the app, runtime and libraries; this is not an offline installation.

The local edition uses React + Vite with a FastAPI adapter. Both editions import the same scientific implementation in `backend/engine.py`.

## GitHub Pages deployment

The `.github/workflows/pages.yml` workflow builds and deploys every push to `main`. In repository **Settings → Pages**, select **GitHub Actions** as the publishing source. Private repositories require a GitHub plan that supports Pages. Repository visibility is managed separately. On a supported private-repository plan, set the Actions repository variable `ENABLE_PRIVATE_PAGES=true` to enable the workflow; public repositories deploy automatically.

To preview the hosted build locally:

```sh
cd frontend
npm ci
npm run build:pages
npm run preview
```

`build:pages` sets `VITE_ENGINE=browser` (POSIX shell). On Windows PowerShell, use `$env:VITE_ENGINE="browser"; npm run build` instead. The build copies the shared engine using `scripts/sync-engine.mjs`; generated files are not committed. Relative asset paths support the repository subdirectory on Pages. The worker pins Pyodide 0.27.7 and its scientific package versions.

## Run locally (Windows PowerShell)
Install Python 3.11+ and Node.js 20.19+ or 22.12+.
For a guided startup, double-click `start_windows.bat` after extracting the project. Alternatively, open two terminals in this extracted folder.

Terminal 1:
```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Terminal 2:
```powershell
cd frontend
npm install
npm run dev
```
Open http://127.0.0.1:5173 . Keep both terminals running. API documentation: http://127.0.0.1:8000/docs . On macOS/Linux replace `py` with `python3` and the venv executable with `.venv/bin/python`.

## Use
Choose analysis purpose, then Confusion matrix: edit counts manually, upload a CSV of paired samples, or import a labeled matrix. The row/column labels must agree. Optional paired-sample columns: model_b, block_id. Enter mapped area/pixel counts for stratified analysis; total area is optional and outputs use the same units. Click Run analysis after editing. Select statistics on Accuracy metrics; choose figures independently on Figures, set palette, dimensions and font, preview or download PNG/JPEG at 300 dpi. Heatmaps use viridis when a categorical palette is selected. Sampling design accepts class weights and anticipated accuracies; comparison uses paired records, with optional block bootstrap.

## Scientific scope
Rows are map labels, columns reference labels; in temporal mode they are T1 and T2. Wilson intervals for unweighted OA/UA/PA, Olofsson-style normal intervals for stratified estimates, optional multinomial percentile bootstrap for additional metrics. No finite-population correction. Sample design estimates assume independent within-stratum samples. Quantity, exchange and shift based on area-proportion matrix; category components sum to twice overall components. Temporal gain/loss intensity is per interval (not annualised). Paired model comparison reports unweighted OA, Kappa, MCC, macro F1, balanced accuracy, mean IoU, quantity, exchange, shift, exact McNemar p and bootstrap intervals for OA and differences. Not a three-map or multi-interval intensity implementation. Undefined metrics are null. Class removal resets weighting and invalidates imported records; weighted merging requires equal expansion factors. No native shapefile import, session persistence, GeoJSON import, or portmanteau metrics in this release.

## Sources
- Pontius: https://wordpress.clarku.edu/rpontius/ (PontiusMatrix41 workbook and associated methods)
- Olofsson et al. 2014: https://doi.org/10.1016/j.rse.2014.02.015
- Notebook: https://github.com/carmengg/map_accuracy_assessment

## Developer tests
From backend: install `requirements-dev.txt` in addition to `requirements.txt`, then run `python -m unittest -v test_main`. Run `npm ci` and `npm run build:pages` from `frontend` to check the hosted production build. The GitHub checks workflow runs the Python benchmark, import, sampling, comparison, HTTP and figure-export tests alongside this build.

## Metric information

Select the circled **i** beside a metric to open its calculation guide. Guides cover the overview, metric checklist and statistics tables, sample-planning results, and paired model-comparison outputs. They include formulas, symbol definitions, the weighted/unweighted matrix construction, confidence-interval methods, and linked methodological references. Matrix guides show the current row, column and diagonal proportions after an analysis has run. Quantity, exchange, shift and persistence distinguish overall from class-level definitions. Temporal guides identify interval fractions explicitly. The dialog supports keyboard navigation, Escape to close, and touch scrolling.

## Beginner tutorial

Open **Tutorial** in the navigation or visit [the tutorial directly](https://mkganyago.github.io/map-accuracy-toolkit/#tutorial). The guide includes ten screenshots of the working app, a downloadable Forest/Crop practice matrix, a paired-sample demonstration CSV, a searchable metric reference, weighted-area and temporal examples, troubleshooting, and a reporting checklist. **Print guide / save PDF** opens every metric entry and uses the browser’s print or PDF destination. Loading the practice example is an explicit action that replaces current inputs; reading the guide preserves them.

Tutorial assets are in `frontend/public/tutorial/`. To regenerate screenshots after changing the UI, build and serve the Pages edition, install Chromium once (`cd frontend && npx playwright install chromium`), then run `npm run tutorial:screenshots --prefix frontend` from the repository root. The script uses `http://127.0.0.1:4173` by default; set `TUTORIAL_APP_URL` for another local preview URL. Rebuild afterward to include the refreshed screenshots. Only demonstration data are captured, and the script checks the unweighted 92.50% and weighted 91.00% benchmark values.

## Native QGIS plugin

An offline **QGIS 3.4** companion is available as an installable ZIP:

- [Download the plugin ZIP](https://github.com/mkganyago/map-accuracy-toolkit/raw/refs/heads/main/qgis/releases/map_accuracy_toolkit-latest.zip)
- [Installation, dependencies and native workflow](qgis/map_accuracy_toolkit/README.md)
- [Plugin source](qgis/map_accuracy_toolkit/) · [QGIS runtime checks](https://github.com/mkganyago/map-accuracy-toolkit/actions/workflows/qgis.yml)

Install through **Plugins → Manage and Install Plugins → Install from ZIP** without unpacking. The native workspace supports editable count matrices, paired CSV files, QGIS layer fields, categorical raster sampling at reference points with CRS transformation and NoData audit, weighted estimates, metric information, figures, sample planning, paired comparison, offline help and session save/restore. Requires scientific libraries in QGIS's own Python environment; see the installation guide for Python 3.6-compatible versions. This first release is distributed here for manual installation and has not been submitted to the official QGIS plugin repository.

Build with `python3 scripts/build_qgis_plugin.py`. The scientific engine and metric definitions are generated from the same sources used by the web app. Python 3.6 syntax, numerical parity, all 19 figure variants and ZIP structure are checked, with additional native tests in the official QGIS 3.4 image and a newer QGIS 3 runtime. Plugin code is GPL-3.0-or-later; the shared scientific source retains its original MIT notice.

The web and native QGIS Beta editions share the approved logo, teal/terracotta identity and SYNTHIA contact address. The current rebranded plugin is `qgis/releases/map_accuracy_toolkit-0.1.7-beta.zip`; `map_accuracy_toolkit-latest.zip` is a stable download alias. Shared source branding assets are in `branding/`.

Accuracy profile includes an optional **Show 95% confidence intervals** checkbox in both editions. The plot overlays analytical user/producer intervals and bootstrap F1 intervals when bootstrap is enabled; undefined intervals are omitted. The former separate confidence-interval figure is no longer listed in the UI. The legacy `intervals` plot API remains available for older clients.

### Online TOC curves (Beta)

The **TOC curves** page compares continuous indices against binary reference observations, with equal or stratified expansion weights, tied-score grouping, uniform/strata baselines, AUC, a threshold slider and full contingency tables. Import CSV, compare up to six indices, and export 300 dpi PNG/JPEG, threshold CSV or full analysis JSON. [Method, worked example, validation and source AUC discrepancy](docs/TOC.md). The QGIS plugin has not been updated with TOC pending online review.

TOC software credit: Zhen Liu, [PyTOC: A Python library for generating Total Operating Characteristic (TOC) Curves](https://github.com/lazygis/pytoc), MIT licence. The online toolkit independently implements the calculations and acknowledges PyTOC as the original Python package.

The online Beta requires explicit acceptance of a [development disclaimer and limitation of liability](docs/DISCLAIMER.md) in a first-use modal. Acceptance is retained in the current browser and renewed when the notice wording changes; if browser storage is blocked it applies only to the current visit. The complete notice is on **Disclaimer**, immediately after **References**, and is linked from the footer; it is not repeated across workspace pages. The notice includes including mandatory independent validation of outputs and a reservation of rights and liabilities that applicable law does not permit to be excluded. The canonical notice is `frontend/src/disclaimer.json`; `npm run build:pages --prefix frontend` synchronises the documentation and downloadable text.

### Raster + reference points (online Beta)

Use **Classification Raster Analysis** to open a classified raster and labelled point vector with [Terrio](https://terrio.dev/), extract full-resolution pixel classes, review exclusions and match class labels. Download compatible paired/matrix CSV, a complete point audit and data sources and processing history, or populate the current confusion matrix and calculate accuracy directly. Includes a 500-point [SMByC / AcATaMa Tinigua teaching example](https://github.com/SMByC/AcATaMa/tree/main/examples), clearly labelled as demonstration data. [Formats, methods, source derivation, limits and tests](docs/RASTER_POINTS.md).

See [Complete online assessment workflow — Beta 7](docs/ASSESSMENT_WORKFLOW.md) for map inspection, original-stratum estimates, saved projects, reports, raster-score TOC, uncertainty, sample generation and remote COG access.

QGIS Beta 0.1.3 adds a native map-preview tab with Esri.WorldImagery, Google Hybrid and OpenTopoMap, an offline native-grid option, raster opacity, class/point legends and on-canvas Zoom, Pan, Inspect and Fit controls. See the plugin README for source selection and session restoration.


### Katanino demo and numerical benchmarks — Web Beta 8 / QGIS Beta 0.1.4

Both editions include **Load Katanino 2020 demo**, a reference-quality checklist, citation/licence attribution and descriptive safeguards for undocumented sampling. QGIS adds explicit class-code matching, complete raster population pixel counts and original-stratum estimation. See [the benchmark and release notes](docs/KATANINO_BENCHMARK.md) for reproducible counts, independent checks and the unsampled code-0 population warning. The installable plugin is [Beta 0.1.7](qgis/releases/map_accuracy_toolkit-0.1.7-beta.zip).


QGIS **Beta 0.1.5** adds the same disclaimer acceptance flow offline, with a dedicated Disclaimer tab after Tutorial & references and acceptance stored in the QGIS profile. The web sidebar scrolls vertically on short desktop screens and at enlarged zoom; phone navigation remains horizontally scrollable.


QGIS **Beta 0.1.6** makes the full native workspace scrollable in both directions, fits the initial window to the available screen, and adds a persistent tab selector for small screens and larger display scaling.


The online menu starts with **Tutorial**. **Classification Raster Analysis** is the raster/reference-point workspace; its introductory workflow, format support and example-source details are available from the circled **i** beside the introduction heading. Existing `#raster-points` links remain supported.


QGIS **Beta 0.1.7** puts Tutorial first and gives **Classification Raster Analysis** its own tab, with detailed raster-workflow instructions in a circled **i** pop-up. Existing matrix and QGIS attribute-pair inputs remain on Data & matrix.


Online **Beta 9** organises the sidebar into five assessment stages: **Start here**, **Prepare data**, **Assess accuracy**, **Present results**, and **Help & information**. Tutorial remains first. Header **New / Open / Save** actions manage project ZIPs from every page; New requests confirmation and clears all assessment inputs to a blank matrix. Existing page bookmarks remain supported.
