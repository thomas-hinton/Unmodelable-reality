# Analysis notebooks

These four notebooks produce every number, table and figure of the report
*Is inequality in access to healthcare shifting from price to waiting times?
Evidence from ESS7 (2014) and ESS11 (2023)* and of its annexes. They are
executed: the outputs shown are those of the final run, and they match the
report.

| Notebook | What it does |
|---|---|
| `01_preparation.ipynb` | Builds the analysis dataset (ESS-19, one row per respondent per wave), checks the counts against the ESS documentation, exports the count tables |
| `02_descriptive_analysis.ipynb` | Weighted Prevalence and Composition, the H1 verdict, the social gradient of France in 2023 |
| `03_analyses.ipynb` | Weighted logistic regressions (H2), Lazarsfeld's elaboration, the territorial effect (H3), the national context (H4) |
| `04_robustness_and_synthesis.ipynb` | The five robustness checks and the final synthesis of H1 to H4 |

## Figure numbers

The notebooks number the figures after their output files
(`outputs/figures/figN_*`). The report numbers them in the order they appear:

| Notebook figure | Output file | In the report |
|---|---|---|
| Figure 1 (notebook 02) | `fig1_operationalisation.svg` | Figure 1 |
| Figure 2 (notebook 02) | `fig2_barrier_composition.png` | Figure 2 |
| Figure 3 (notebook 02) | `fig3_social_gradient_france_2023.png` | Figure 4 |
| Figure 4 (notebook 03) | `fig4_country_cost_vs_waiting.png` | Figure 5 |
| Figure 5 (notebook 02) | `fig5_unmet_healthcare_need_prevalence.png` | Figure 3 |
| Figure 6 (notebook 03) | `fig6_predicted_barriers_by_income.png` | not in the report |

## Note for the opposing group: rerunning the notebooks

The notebooks can be read as they are, outputs included. To rerun them you
need two things that are not in the notebook files.

**The raw ESS data.** The raw ESS files are not included: they must be
downloaded from the ESS Data Portal, <https://ess.sikt.no/en/> (a free
account is needed), in SPSS (`.sav`) format with all variables:

| File | Edition | DOI | Folder |
|---|---|---|---|
| ESS7 (2014) integrated file | 2.3 | <https://doi.org/10.21338/ess7e02_3> | `data/raw/ess7/data/` |
| ESS7 sample design data file (SDDF) | 1.2 | <https://doi.org/10.21338/ess7sddfe1_2> | `data/raw/ess7/sddf/` |
| ESS11 (2023) integrated file | 4.2 | <https://doi.org/10.21338/ess11e04_2> | `data/raw/ess11/data/` |

**The project's Python package.** The notebooks are thin: every rule
(missing codes, Barriers, weights, confidence intervals, models) lives in the
package `ess_access` (`src/ess_access/`), installed with `uv sync` from
`pyproject.toml` and `uv.lock`. The coding decisions are recorded in
`docs/ess-data-facts.md`.

Then run the notebooks in order, 01 first: 02, 03 and 04 read the dataset it
writes.

The vocabulary is defined in the report and in [`GLOSSARY.md`](../GLOSSARY.md).
