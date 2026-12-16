# Online Total Operating Characteristic (TOC)

The online Beta implements observation-level TOC following Liu, Z. & Pontius, R. G. Jr. (2021), *The Total Operating Characteristic from Stratified Random Sampling with an Application to Flood Mapping*, Remote Sensing 13, 3922. [Article and equations](https://doi.org/10.3390/rs13193922). The QGIS plugin is unchanged; its integration is deferred for online review.

## Original Python package citation

Liu, Z. **PyTOC: A Python library for generating Total Operating Characteristic (TOC) Curves.** GitHub, [lazygis/pytoc](https://github.com/lazygis/pytoc). MIT licence; original repository copyright © 2021 lazygis. Cite this original Python package alongside the Liu & Pontius (2021) methods article when describing the TOC software lineage.

The online toolkit independently implements the calculations in `backend/toc.py`; it does not bundle or call PyTOC. This credit acknowledges the original Python package and does not imply author endorsement. TOC metric dialogs, the References page, tutorial, plot exports and result JSON include the package credit.

## Inputs and workflow

Open **TOC curves** in the online navigation. Import/paste a CSV with a header and 2–100,000 observations (20 MB maximum), select a binary 0/1 reference column, and choose up to six numeric index columns. Missing or nonfinite selected values cause explicit row-specific errors; records are not silently filtered. Each score can diagnose presence from higher values (score ≥ threshold) or lower values (score ≤ threshold). Equal scores enter as one group, producing one point per distinct score plus the origin.

Census/simple random sampling uses equal observation weights E/n, where E defaults to n or can be supplied as a population extent. Stratified sampling requires an identifier on each row and a positive population size Sₘ for every stratum. Each weight is Sₘ/nₘ, not the sampled stratum frequency. Stratum sizes must use common units and cover the whole study population; unsampled population strata cannot be estimated. A separate positive integer rank orders the strata baseline. Rank 1 enters first. Ranks are user supplied from prior knowledge, not optimized against reference outcomes.

The interactive SVG and Python PNG/JPEG exports share the computed coordinates. Checkboxes show/hide the uniform baseline, strata baseline, quantity-match stars and threshold labels, and switch axes between population units and percentages of the same extent. The vertical axis maximum is abundance (or abundance/extent × 100), rather than always 100%. Axis lengths are equal on screen. The threshold slider, rank field and chart selection inspect actual points, with a full 2×2 contingency table and totals. Numeric labels round for display only; JSON/CSV retain numeric precision.

Exports include PNG/JPEG at 300 dpi, all thresholds as CSV, and input/settings/results as JSON. For the rank-0 origin, the CSV threshold is blank (JSON null): it represents no diagnosed presence, not a zero score. AUC and table metrics in the export follow the selected sampling weights. No uploaded input data are sent to a server in the GitHub Pages edition.

## Equations

Let rᵢ be reference presence and Iᵢ be diagnosed presence at a threshold. Let E be extent, P reference abundance, D diagnosed presence, H hits, F false alarms, M misses and C correct rejections.

- E = Σwᵢ; P = Σwᵢrᵢ.
- D = ΣwᵢIᵢ; H = ΣwᵢrᵢIᵢ (paper Equations 1–5).
- F = D − H; M = P − H; C = E − P − F.
- Feasible bounds: max(0, D − (E − P)) ≤ H ≤ min(D, P).
- Uniform baseline: H = PD/E; its AUC is 0.5.
- AUC = [Σⱼ(Dⱼ−Dⱼ₋₁)(Hⱼ+Hⱼ₋₁)/2 − P²/2] / [P(E−P)].

The AUC numerator is the trapezoid area under the curve **within the feasible parallelogram**. Subtracting P²/2 removes the impossible bottom-right triangle; P(E−P) is the parallelogram area. This gives 1 for perfect ranking, 0 for reversed perfect ranking and 0.5 for a single tied group. Linear segments give tied presence/absence pairs half credit. Independently, this equals the weighted probability that a randomly selected presence ranks earlier than an absence, with half credit for a tie.

At a selected threshold, user accuracy = H/(H+F), producer accuracy = H/P, F1 = 2H/(2H+F+M), IoU = H/(H+F+M), quantity difference = |F−M| and allocation difference = 2min(F,M). The two differences sum to F+M and are population sizes, not percentages unless explicitly divided by E. Undefined user accuracy at the origin is omitted.

A star is drawn at D=P using interpolation along the TOC. It may not be attainable by a score threshold, especially within a tied group. The inspector's “nearest actual quantity-match threshold” chooses the actual point with minimum |D−P|, breaking equal-distance ties in favor of the earlier rank. It is not an automatically optimal threshold.

## Published example and AUC discrepancy

[Example CSV](../frontend/public/tutorial/toc_pontius_example.csv) transcribes the 14 observations in Table 1, attributed to Liu & Pontius (2021), CC BY 4.0. Stratum sizes are 20, 40 and 40 km², sampled counts 2, 8 and 4, weights 10, 5 and 10 km² per observation. Lower elevation ranks first. E=100 and P=40 km². Its coordinates are:

| Threshold | D | H |
|---|---:|---:|
| Origin | 0 | 0 |
| 11 | 10 | 10 |
| 22 | 15 | 15 |
| 31 | 25 | 15 |
| 42 | 30 | 20 |
| 52 | 45 | 30 |
| 63 | 55 | 40 |
| 72 | 70 | 40 |
| 83 | 80 | 40 |
| 93 | 100 | 40 |

Threshold 42 gives H=20, F=10, M=20 and C=50 km², matching the paper. The strata baseline is (0,0), (20,10), (60,30), (100,40), also matching the paper.

**The paper's prose quotes AUC 0.82 for elevation and 0.53 for strata. Those values do not reproduce from its tabulated weighted coordinates using its stated parallelogram definition.** Direct integration yields area 2875 for elevation and 2300 for strata. The lower-triangle area is 800 and parallelogram area is 2400, yielding elevation AUC = 2075/2400 = **0.8645833333** and strata AUC = 1500/2400 = **0.625**. The implementation reports these recalculated values and flags the discrepancy in its methodology panel. Tests independently verify both by weighted pairwise concordance. We do not infer the reason for the source discrepancy.

## Validation and limits

`backend/test_toc.py` checks the published threshold counts and weights, independent pairwise AUC over 30 random stratified datasets with ties, perfect/reversed/constant scores, score-direction reversal, record-order invariance, population-size scaling, prevalence above one half, invalid/missing values and strata, HTTP behavior, and both 300 dpi image formats. `scripts/test-toc-browser.mjs` exercises actual Pyodide, imports, multiple indices, state invalidation, threshold values, CSV/JSON/PNG/JPEG downloads, info buttons and mobile/desktop layout. Start a Pages preview on port 4173, then run `node scripts/test-toc-browser.mjs`; override `TOC_APP_URL` for the hosted site. Set `TOC_CAPTURE=1` to refresh the TOC tutorial screenshot.

Optional 200–1,000 bootstrap resamples provide 95% pointwise curve bands and AUC percentile intervals. Paired observations are resampled within the original strata; optional spatial blocks must be nested within strata and each stratum needs at least two resampling units. Population sizes remain fixed. Bands use a common diagnosed-fraction grid; they are pointwise, not simultaneous envelopes, and can exceed the estimated parallelogram because reference abundance varies between resamples. A census receives no sampling intervals. No finite-population correction or reference-label uncertainty is included. The SYNTHIA bootstrap extension is separate from the original PyTOC package. See `backend/test_extensions.py` for deterministic uncertainty checks.

Classification Raster Analysis can sample up to six continuous bands and transfer binary reference labels, scores, original strata and blocks directly to TOC. Threshold choices include minimum quantity difference, weighted error cost, maximum F1, IoU or overall agreement. Diagnostic ability on training data or on observations used to tune thresholds requires independent held-out validation. Categorical-index ranking and custom threshold increments remain outside this release.
