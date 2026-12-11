# Unmodelable-reality

EPF S9 course "Unmodelable Reality": a policy brief built only on European Social Survey (ESS) data.

**Question:** is inequality in access to healthcare shifting from price to waiting times? We compare ESS round 7 (2014) and ESS round 11 (2023) on the ESS-19, the 19 countries present in both rounds, with a focus on France against the Comparison group (the other 18). The vocabulary (Unmet healthcare need, Barrier, Cost / Waiting / Geographic / Supply barrier, Healthcare need, Prevalence, Composition, ESS-19, Comparison group) is defined in [`GLOSSARY.md`](GLOSSARY.md).

> **This repository is private and must stay private.** `doc/` holds copyrighted course texts and email addresses. Project policy: raw and processed data (`data/raw/`, `data/processed/`) must never be committed; only their READMEs are tracked. Never make the repository public.

## Setup

Requirements: [`uv`](https://docs.astral.sh/uv/), and [Quarto](https://quarto.org/) to render the report. R and LaTeX are not used.

```bash
uv sync          # creates .venv with Python 3.12 and the pinned dependencies from uv.lock
uv run pytest    # runs the test suite
```

## Getting the data

The data is not in the repository. Download it yourself from the ESS Data Portal, <https://ess.sikt.no/en/>. You need a (free) ESS account to download.

Download, in **SPSS (`.sav`) format** and with **all variables** (no subsetting of variables or countries):

| What | Edition | Put it in |
|---|---|---|
| ESS7 (2014) integrated file | **2.3** | `data/raw/ess7/data/` |
| ESS7 SDDF (sample design data file: `psu`, `stratum`) | **1.2** | `data/raw/ess7/sddf/` |
| ESS7 documentation: source main questionnaire, Data Documentation Report (ed. 3.2), Appendix A7 codebook (ed. 1.0), and the ESS weighting guide | as listed | `data/raw/ess7/docs/` |
| ESS11 (2023) integrated file | **4.2** | `data/raw/ess11/data/` |
| ESS11 documentation: source questionnaires, Country Documentation Report (ed. 4.0), Appendix A7 codebook (ed. 4.1), and the ESS weighting guide | as listed | `data/raw/ess11/docs/` |

The documents are listed under *Documents* on each round's study page on the portal. For ESS11 the data documentation report is called the *Country Documentation Report* (fieldwork, mode of data collection and response rates by country). The ESS weighting guide is the *Guide to Using Weights and Sample Design Indicators with ESS Data* (Kaminska, V1.2, 6 July 2023), the *Weighting ESS data (User guide)* link on the same pages; keep a copy in each round's `docs/` folder, as it covers both rounds. The ESS11 Appendix A7 codebook is edition 4.1, the latest on the portal; the ESS11 edition 4.2 download also ships an HTML codebook (`ESS11e04_2 codebook.html`), worth keeping in `docs/`.

Keep exactly one `.sav` file in each `data/` folder and in `ess7/sddf/`. From round 9 on the integrated file already holds `psu` and `stratum`, so ESS11 needs no SDDF (its `sddf/` folder stays empty); for ESS7 they are only in the SDDF, which is joined to the data on `cntry` + `idno`.

Raw-data layout:

```
data/
├── raw/            gitignored (only its README is tracked)
│   ├── ess7/
│   │   ├── data/   ESS7 integrated file, edition 2.3 (.sav)
│   │   ├── sddf/   ESS7 SDDF (.sav)
│   │   └── docs/   ESS7 documentation
│   └── ess11/
│       ├── data/   ESS11 integrated file, edition 4.2 (.sav)
│       ├── sddf/   empty: not needed for ESS11
│       └── docs/   ESS11 documentation
└── processed/      gitignored: derived datasets, always rebuildable from data/raw/
```

## Data sources and citations

The files in `data/raw/` come from the ESS Data Portal (downloaded 10 December 2026). The distributor of all three is Sikt. Citations as the portal's *Citation* link gives them (title, edition, year, DOI); the report must reformat them to APA 7:

- European Social Survey European Research Infrastructure (ESS ERIC) (2023) ESS7 - integrated file, edition 2.3 [Data set]. Sikt - Norwegian Agency for Shared Services in Education and Research. <https://doi.org/10.21338/ess7e02_3>.
- European Social Survey European Research Infrastructure (ESS ERIC) (2019) ESS7 - sample data (SDDF), edition 1.2 [Data set]. Sikt - Norwegian Agency for Shared Services in Education and Research. <https://doi.org/10.21338/ess7sddfe1_2>.
- European Social Survey European Research Infrastructure (ESS ERIC) (2026) ESS11 - integrated file, edition 4.2 [Data set]. Sikt - Norwegian Agency for Shared Services in Education and Research. <https://doi.org/10.21338/ess11e04_2>.

## Checking the download

```bash
uv run verify-raw-data                      # checks data/raw/
uv run verify-raw-data --raw-dir other/dir  # checks another folder
```

The script prints one `PASS`/`FAIL` line per check, then a "What to fix" list naming exactly what to re-download. It exits with status 1 if any check fails. It checks that:

- the ESS7 and ESS11 integrated files (and the SDDFs) exist and can be read, rows included (an interrupted download is caught);
- each file is the expected round (`essround` 7 / 11) and, when the file records it, the expected edition (2.3 / 4.2);
- all ESS-19 countries are present in each round: AT, BE, CH, DE, EE, ES, FI, FR, GB, HU, IE, IL, LT, NL, NO, PL, PT, SE, SI;
- the variables the analysis needs are present in each round (identification, Unmet healthcare need and Barriers `medtr*`, Healthcare need, social position and controls, weights `dweight`, `pspwght`, `pweight`, `anweight`);
- `psu` and `stratum` are available: in the ESS11 integrated file (or an ESS11 SDDF), and in the ESS7 SDDF, which must join the ESS7 data on `cntry` + `idno` for every ESS-19 respondent: every `idno` present and numeric in both files, exactly one design row per respondent.

A note on `anweight` in ESS7: the ESS weighting guide (V1.2, 2023) says `anweight` is only provided from round 9 on and must be derived as `pspwght * pweight` for earlier rounds. The ESS7 edition 2.3 release note on the ESS Data Portal (24 November 2023) says this edition adds `anweight` to the integrated file, so the script requires it. A missing `anweight` in ESS7 means an older edition.

## Report

The report is written in Quarto and rendered to PDF by Typst, which ships with Quarto: no LaTeX needed.

### Installing Quarto without admin rights

On Linux or WSL, unpack Quarto in your home folder and link it into `~/.local/bin` (which must be on your `PATH`):

```bash
QUARTO_VERSION=1.11.9
mkdir -p ~/.local/opt ~/.local/bin
curl -fsSL https://github.com/quarto-dev/quarto-cli/releases/download/v$QUARTO_VERSION/quarto-$QUARTO_VERSION-linux-amd64.tar.gz \
  | tar -xz -C ~/.local/opt
ln -sf ~/.local/opt/quarto-$QUARTO_VERSION/bin/quarto ~/.local/bin/quarto
quarto --version
```

On Windows or macOS, use the installer from <https://quarto.org/docs/get-started/> (the Windows `.zip` needs no admin rights either).

### Rendering

From the repository root:

```bash
quarto render
```

This writes `report/report.pdf` (the four parts and the references) and `report/annexes.pdf` (Annexes A to F, a separate document with the same layout), both gitignored. `_quarto.yml` makes the repository root a Quarto project, so the report can include files from `outputs/`; it renders only `report/report.qmd` and `report/annexes.qmd`.

### Regenerating everything from the raw data

From a fresh download, in this order (about five minutes in all):

```bash
uv sync
uv run verify-raw-data
uv run pytest
for nb in notebooks/0*.ipynb; do
  uv run jupyter nbconvert --to notebook --execute --inplace "$nb"
done
uv run annex-tables   # writes the annex tables (outputs/tables/annex_*.md) from the exported CSVs
quarto render         # writes report/report.pdf and report/annexes.pdf
```

### How the report is organised

- `report/annexes.qmd`: the annexes, rendered to their own PDF; the report refers to them by letter, as cross-references do not work across the two documents.
- `report/report.qmd`: the text, and in its YAML header the cover-page details (title, members, teacher, class, date; an optional group name for the running header) and the AI-use statement. The member names also fill the footer.
- `report/typst-template.typ`, `report/typst-show.typ`: the EPF layout (cover page with the logo, running header with the short title and the group, footer "EPF Montpellier 2026-2027 · Page X of Y · member names"). Body pages are numbered from 1; the cover page is not counted.
- `report/references.bib`: the bibliography, rendered in APA 7 by `report/apa.csl` (the official CSL style).
- `report/assets/epf-logo.png`: the EPF logo, stored locally. `report/fonts/`: the Carlito font (SIL Open Font License), so the PDF looks the same on every machine.
- Page budget: 5–10 pages for the four parts, annexes excluded. Set `part-page-break: true` in the YAML header to start each part on a new page, only if the budget allows it.
- Figures and tables are included from `outputs/`, never copy-pasted. Each figure has a title that states the finding (the caption, above the figure), then a source line underneath, such as "Source: ESS7 ed. 2.3, ESS11 ed. 4.2, weighted (anweight), N = …", and must be readable in black and white. In `report.qmd`:

  ```markdown
  ::: {#fig-name}

  ![](../outputs/figures/name.png){width=80%}

  {{< include ../outputs/figures/name.source.md >}}

  The title states the finding

  :::
  ```

  The source line is written by the notebook next to the figure (`name.source.md`), so that its N comes from the data; the title is written in the report.

## Notebooks

Notebooks are thin: the domain rules live in `src/ess_access/`, and each notebook runs them on the real data and shows the result. Run them from the repository root, after `uv run verify-raw-data` passes:

```bash
uv run jupyter lab                                                   # then "Restart & Run All"
uv run jupyter nbconvert --to notebook --execute --inplace notebooks/01_preparation.ipynb
```

Run notebook 01 first: notebooks 02, 03 and 04 read the analysis dataset it writes. Running the four in order ("Restart & Run All" in each, or `nbconvert` as above) rebuilds every table and figure from the raw data, with no manual step.

- `notebooks/01_preparation.ipynb`: builds the analysis dataset with `ess_access.prepare` and writes it to `data/processed/analysis_dataset.parquet`; checks the respondents per country and wave against DDR7 and CDR11; exports the unweighted counts by country, wave and Barrier to `outputs/tables/unweighted_counts_unmet_healthcare_need_barriers.csv`.
- `notebooks/02_descriptive_analysis.ipynb`: runs `ess_access.estimate` (about a minute): weighted Prevalence and Composition by country and wave, for France, the Comparison group and the ESS-19, each with its 95 % CI and unweighted n; prints the H1 verdicts for France and the ESS-19 with the figures behind them; gives the descriptive social gradient of France in 2023 (Cost and Waiting barrier Prevalence by income quintile and by education); exports Figure 2 (Barrier Composition), Figure 3 (the social gradient of France 2023) and Figure 5 (Unmet healthcare need Prevalence by country) to `outputs/figures/`, and `prevalence.csv`, `composition.csv`, `social_gradient_france_2023.csv` and `h1_verdict.csv` to `outputs/tables/`.
- `notebooks/03_analyses.ipynb`: runs `ess_access.models` (a few seconds), and `ess_access.estimate` for H3 and H4: the H2 logistic regressions of the Waiting and Cost barriers, 2023, on the ESS-19 and France; prints the H2 verdict with the odds ratio behind it; the pooled 2014 + 2023 models with the wave × income interaction; the Lazarsfeld elaboration (income → Unmet healthcare need and → Waiting barrier, with and without Healthcare need), with a written reading; exports Figure 6 (predicted Prevalence by income quintile) to `outputs/figures/`, and `h2_odds_ratios.csv` (full output, for the annexes), `h2_key_odds_ratios.csv` (income and education, for Part 3), `h2_verdict.csv`, `h2_interaction_tests.csv` and `h2_predicted_by_income.csv` to `outputs/tables/`. Then H3: the Prevalence of the Geographic and Waiting barriers by urban/rural and by the five `domicil` categories (France and ESS-19, 2014 and 2023), the rural vs urban regressions, the H3 verdicts with the odds ratios behind them and a written reading; exports `h3_prevalence_by_area.csv`, `h3_odds_ratios.csv` and `h3_verdict.csv`. Then H4: the weighted Composition of the Cost and Waiting barriers in each ESS-19 country and wave, with the unweighted n of people with an Unmet healthcare need, the cross-country Spearman correlation and the H4 verdicts, with a written reading; exports Figure 4 (country scatter, one arrow from 2014 to 2023) to `outputs/figures/`, and `h4_country_composition.csv` and `h4_verdict.csv` to `outputs/tables/`.
- `notebooks/04_robustness_and_synthesis.ipynb`: runs `ess_access.robustness` (about a minute and a half): the five robustness checks of issue #13, each rerunning the hypotheses it touches with the same pre-registered criteria, a written reading, and the **final synthesis** of H1 to H4 (each confirmed / nuanced / refuted, with its figures, its robustness and what does not support the thesis); exports `robustness.csv` (each check × hypothesis: main verdict, check verdict, same or not, figures of both; annex E) and `robustness_benchmark.csv` (France, the Comparison group and the population-weighted benchmark, for check 5) to `outputs/tables/`.

### Estimation rules

From spec #2 and issue #8, applied by `ess_access.estimate`:

- **Prevalence** (primary measure, "% of the population"): base = everyone whose indicator is known. **Composition** (secondary measure, "% of people with an Unmet healthcare need"): base = respondents with an Unmet healthcare need whose reasons are known; the shares do not sum to 100 %.
- **Weights**: `pspwght` within one country, `anweight` for the ESS-19 pool.
- **95 % CIs**: Taylor linearisation with `psu`, `stratum` and the weight (`samplics`), the base estimated as a domain of the whole sample. Fallback where a country lacks design information (none does in ESS7 or ESS11): standard errors clustered by country for pooled estimates; a single country, which cannot be clustered by country, is treated as a simple random sample. Each fallback is flagged in the `design_fallback` column.
- **Comparison group**: the unweighted mean of the 18 country estimates other than France; its variance is the sum of the country variances over 18², the countries being independent samples.
- **ESS-19**: the 19 countries pooled with `anweight`.
- **H1** (pre-registered): confirmed if the Cost barrier Prevalence falls and the Waiting barrier Prevalence rises between 2014 and 2023, each with non-overlapping 95 % CIs; nuanced if only one of the two movements is observed; refuted otherwise. Computed for France and for the ESS-19.
- **Social gradient by group** (Figure 3): each income quintile ("not declared" included) or education level is a domain of the whole country-wave sample, with Taylor CIs.
- **H4** (pre-registered): the weighted Composition (`pspwght` within the country) of the Cost barrier and of the Waiting barrier in each ESS-19 country and wave; confirmed if the Spearman correlation across the 19 countries between the two is negative, refuted if positive or zero. With 19 countries it is read as a tendency (the p-value is reported, not used). 2023 gives the verdict; 2014 is reported.

### Regression rules

From spec #2 and issue #10, applied by `ess_access.models`:

- **Models**: weighted logistic regressions on the whole population (not only people with an Unmet healthcare need). Predictors: income quintile (reference Q1, "not declared" kept), education (reference low), age group, gender, urban/rural, Healthcare need (`health`, reference "very good"; `hlthhmp`, reference not hampered), and country fixed effects for the ESS-19.
- **Weights and variance**: `anweight` for the ESS-19, `pspwght` for France alone; standard errors clustered by psu, made unique within country and wave (`statsmodels` GLM with `var_weights`). `samplics` has no logistic regression, so this is the practical equivalent of Taylor linearisation; the strata are not used, which makes the standard errors slightly conservative.
- **Sample**: complete cases on the outcome and every control, Healthcare need included even in the models that leave it out, so that models with and without it compare the same respondents. A term whose respondents are all cases or all non-cases is separated: flagged `estimable` false, with no odds ratio.
- **Pooled 2014 + 2023 model**: income × 2023 terms and country × wave fixed effects; the country-waves without income data (Estonia 2014) are left out. A joint Wald test says whether the income gradient changed.
- **H2** (pre-registered): confirmed if the odds ratio of Q5 vs Q1 for the Waiting barrier, 2023, is below 1 with a 95 % CI excluding 1; refuted if the CI includes 1; an OR above 1 with a CI excluding 1 is an "inverse gradient", a separate finding. The ESS-19 model gives the verdict; France is reported.
- **H3** (pre-registered): weighted logistic regressions of the Geographic barrier and of the Waiting barrier on rural vs urban (reference urban, from `domicil`), controlling for Healthcare need, income quintile, age group and country (ESS-19) only. Confirmed if either rural vs urban odds ratio is above 1 with a 95 % CI excluding 1; otherwise refuted, with the direction reported. The ESS-19 2023 models give the verdict; ESS-19 2014 and France (2014, 2023) are reported. `region` is not used (not harmonised across waves, facts note decision 8).

### Robustness rules

From issue #13 and the facts note (decision 4), applied by `ess_access.robustness` in notebook 04. Each check changes one choice and reruns the hypotheses it touches (H1: France and ESS-19; H2: ESS-19 verdict, France reported; H4: 2023 verdict, 2014 reported):

1. the Waiting barrier as `medtrwl` alone, then `medtrnaa` alone (H1, H2);
2. the feeling about household income, `subjective_income` from `hincfel` (reference "very difficult", "not declared" kept), instead of the income quintiles; the H2 criterion is applied to "living comfortably" vs "very difficult" (H2);
3. the Supply barrier instead of the Waiting barrier (H1, H2, H4);
4. the data-collection mode: (a) the ESS11 video interviews leave every base (their indicators are set to missing, so the face-to-face respondents are a domain of the whole sample; dropping the rows would leave Finnish strata with a single psu); (b) NO, FI and SE (10 % or more video interviews) are dropped from both waves (H1, H4). Dropping every mode-change country would drop France;
5. the benchmark of France as the 18 other countries pooled with `anweight` (`ESS-19 without France, pooled`) instead of the equal-weight Comparison group; the H1 criterion is applied to both benchmarks, on Prevalence and on Composition.

H3 is touched by none of the checks.

### The analysis dataset

One row per respondent per wave, ESS-19 only (36,535 in 2014, 30,638 in 2023). Rules from `docs/ess-data-facts.md`:

- `wave`: 2014 (ESS7) or 2023 (ESS11), from `essround`.
- `unmet_healthcare_need`: 1 / 0 from `medtrun`; missing for refusal, don't know, no answer.
- Barriers, for everyone: 0 without an Unmet healthcare need; with one, 1 if the reason is marked. `cost_barrier` = `medtrnp`; `waiting_barrier` = `medtrwl` or `medtrnaa`; `geographic_barrier` = `medtrnl`; `supply_barrier` = Waiting or Geographic. Single items: `time_off_work` (`medtrnt`), `other_commitments` (`medtroc`), `waiting_list` (`medtrwl`), `no_appointment` (`medtrnaa`), `other_reason` (`medtroth`). Every one is missing when the Unmet healthcare need is missing, or when only refusal / don't know / no answer was marked as a reason.
- `did_not_need_care`: from `medtrnu`, only among respondents without an Unmet healthcare need (1 did not need care, 0 got the care needed).
- Covariates with every missing-value code set to missing: `health`, `hlthhmp`, `dshltgp`, `dshltms`, `hinctnta`, `hincfel`, `eisced` (0 and 55 also missing), `mnactic`, `agea`, `gndr`, `domicil`, `brncntr`. `income_not_available` marks the country-waves without any income data (Estonia 2014, omitted by the ESS), as distinct from income not declared by a respondent. `subjective_income` labels `hincfel` (very difficult, difficult, coping, living comfortably, not declared), for robustness check 2.
- Weights `anweight`, `pspwght`, `pweight`, `dweight`; design variables `psu`, `stratum` (from the SDDF for ESS7, on `cntry` + `idno`) and `design_info_missing` (country-waves where some respondent lacks them).
- `collection_mode` per country and wave, `mode_changed` (CH, FI, FR, GB, NL, NO, SE), `video_interview` (ESS11 `mode` = 2).

## Repository layout

- `src/ess_access/`: Python code (`verify_raw_data.py`: the raw-data check; `prepare.py`: the analysis dataset and the count table; `estimate.py`: Prevalence, Composition and the H1 to H4 verdicts; `models.py`: the weighted logistic regressions; `robustness.py`: the robustness checks and their table; `figures.py`: the report figures).
- `notebooks/`: the analysis notebooks (see [Notebooks](#notebooks)).
- `tests/`: tests, run on tiny synthetic `.sav` files written by the tests themselves.
- `report/`: the Quarto report (see [Report](#report)).
- `outputs/`: figures and tables exported for the report.
- `data/`: raw and processed data, never committed.
- `doc/`: course documents (instructions, lectures, practicals, readings).
- `GLOSSARY.md`: the study's vocabulary.
- `docs/ess-data-facts.md`: facts checked in the ESS documentation and data files (missing codes, question wording and routing, collection mode, fieldwork, weights, design variables, editions). Preparation follows it.
