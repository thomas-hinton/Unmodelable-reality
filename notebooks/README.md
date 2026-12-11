# Analysis notebooks

These four notebooks produce every number, table and figure of the report
*Is inequality in access to healthcare shifting from price to waiting times?
Evidence from ESS7 (2014) and ESS11 (2023)* and of its annexes. They are
executed: the outputs shown are those of the final run, and they match the
report.

| Notebook | What it does |
|---|---|
| `01_preparation.ipynb` | Builds the analysis dataset (ESS-19, one row per respondent per wave), checks the counts against the ESS documentation, exports the count tables |
| `02_descriptive_analysis.ipynb` | Weighted Prevalence and Composition, the H1 verdict, the social gradient of France in 2023; Figures 2, 3 and 5 |
| `03_analyses.ipynb` | Weighted logistic regressions (H2), Lazarsfeld's elaboration, the territorial effect (H3), the national context (H4); Figures 4 and 6 |
| `04_robustness_and_synthesis.ipynb` | The five robustness checks and the final synthesis of H1 to H4 |

## Note for the opposing group: the raw data is not included

The raw ESS files are not included: they must be downloaded from the ESS
Data Portal, <https://ess.sikt.no/en/> (a free account is needed). To rerun the notebooks, download, in SPSS (`.sav`) format with all
variables:

| File | Edition | DOI |
|---|---|---|
| ESS7 (2014) integrated file | 2.3 | <https://doi.org/10.21338/ess7e02_3> |
| ESS7 sample design data file (SDDF) | 1.2 | <https://doi.org/10.21338/ess7sddfe1_2> |
| ESS11 (2023) integrated file | 4.2 | <https://doi.org/10.21338/ess11e04_2> |

Put them in `data/raw/ess7/data/`, `data/raw/ess7/sddf/` and
`data/raw/ess11/data/`, then run the notebooks in order, 01 first (02, 03 and 04
read the dataset it writes). The notebooks import the project's Python package
(`src/ess_access/`), where every rule lives (missing codes, Barriers, weights,
confidence intervals, models); the editions and the coding decisions are
recorded in `docs/ess-data-facts.md`. Without the raw files, the notebooks can
still be read as they are, outputs included.

The vocabulary (Unmet healthcare need, Barrier, Cost / Waiting / Geographic /
Supply barrier, Healthcare need, Prevalence, Composition, ESS-19, Comparison
group) is defined in the report and in `GLOSSARY.md`.
