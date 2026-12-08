# Tinigua raster and labelled reference points — teaching example

Source: [SMByC / IDEAM Colombia, AcATaMa examples](https://github.com/SMByC/AcATaMa/tree/main/examples). [Original documentation](https://smbyc.github.io/AcATaMa/install_and_example.html). Distributed under the source repository's GPL-3.0 licence; see LICENSE. Copyright remains with the upstream authors. No endorsement is implied.

Upstream describes this as a 2019–2020 Tinigua National Natural Park forest-change demonstration and explicitly states that the example is not official/real data. Do not treat its results as official forest accuracy estimates.

`classified.tif` is the unchanged upstream thematic raster (nodata 0). `reference.gpkg` retains the 500 original simple-random-sampling point locations, with `ref_class` and `ref_label` added by joining the upstream YAML's `samples.sample_id` to point `id`, then resolving `label_id` using `labeling_buttons`. Reference labels were not sampled from the raster or invented. `source-config.yaml` is the original configuration. `data_sources.json` records derivation and SHA256 hashes.

Codes: 1 = Stable Forest; 2 = Deforestation; 3 = No information; 5 = Non-Stable Forest. Choose `ref_class` as the reference field. Code 3 is retained as a class; only raster nodata 0 is automatically excluded. The upstream interpretation unit is 3×3 pixels; this app samples the single containing pixel, so comparisons can differ from upstream reports.
