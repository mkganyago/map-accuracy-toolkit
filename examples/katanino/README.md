# Katanino 2020 demonstration and numerical benchmark

Picoli, M. (2024). Land Use and Land Cover Mapping of Katanino Forest Reserve, Zambia (2019–2023) (Version 1.0) [Data set]. Zenodo. https://doi.org/10.5281/zenodo.11204298

Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See LICENSE.txt and data_sources.json for credits, changes and source-file hashes.

Load KAT_2020.tif and the KAT_validation_samples shapefile (or reference_points.zip online), choose new_label as the reference field, and map code 1 to Forest and 2 to Non-forest. The original 190 point geometries and labels are preserved. Raw counts: [[88,1],[18,83]], map rows/reference columns; overall accuracy 171/190 = 90%.

benchmark.json stores exact fraction oracles for class accuracies, F1, IoU, errors and disagreement components. The source labels are repository validation labels; independence, observation date, interpretation unit and sampling design are not independently established. The demo defaults to descriptive results with population intervals suppressed. Do not use training observations as independent reference data or infer sampling weights from sample frequencies.
