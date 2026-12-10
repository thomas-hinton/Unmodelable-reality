# Unmodelable-reality

EPF S9 course "Unmodelable Reality": a policy brief built only on European Social Survey (ESS) data.

**Question:** is inequality in access to healthcare shifting from price to waiting times? We compare ESS round 7 (2014) and ESS round 11 (2023) on the ESS-19, the 19 countries present in both rounds, with a focus on France against the Comparison group (the other 18). The vocabulary (Unmet healthcare need, Barrier, Cost / Waiting / Geographic / Supply barrier, Healthcare need, Prevalence, Composition, ESS-19, Comparison group) is defined in [`GLOSSARY.md`](GLOSSARY.md).

> **This repository is private and must stay private.** `doc/` holds copyrighted course texts and email addresses. Project policy: raw and processed data (`data/raw/`, `data/processed/`) must never be committed; only their READMEs are tracked. Never make the repository public.

## Setup

Requirements: [`uv`](https://docs.astral.sh/uv/). R is not used.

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
| ESS7 SDDF (sample design data file: `psu`, `stratum`) | latest | `data/raw/ess7/sddf/` |
| ESS7 documentation (questionnaire, data documentation report, codebook) and the ESS weighting guide | matching 2.3 | `data/raw/ess7/docs/` |
| ESS11 (2023) integrated file | **4.2** | `data/raw/ess11/data/` |
| ESS11 SDDF, only if `psu` and `stratum` are not in the integrated file | latest | `data/raw/ess11/sddf/` |
| ESS11 documentation (questionnaire, data documentation report, codebook) and the ESS weighting guide | matching 4.2 | `data/raw/ess11/docs/` |

The ESS weighting guide is the *Guide to Using Weights and Sample Design Indicators with ESS Data* (v1.1, 2020), public at <https://www.europeansocialsurvey.org/sites/default/files/2023-06/ESS_weighting_data_1_1.pdf>; keep a copy in each round's `docs/` folder, as it covers both rounds.

Keep exactly one `.sav` file in each `data/` and `sddf/` folder. From round 9 on the integrated file already holds `psu` and `stratum`; for ESS7 they are only in the SDDF, which is joined to the data on `cntry` + `idno`.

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
│       ├── sddf/   ESS11 SDDF (.sav), optional
│       └── docs/   ESS11 documentation
└── processed/      gitignored: derived datasets, always rebuildable from data/raw/
```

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

A note on `anweight` in ESS7: the ESS weighting guide (v1.1, 2020) says `anweight` is only provided from round 9 on and must be derived as `pspwght * pweight` for earlier rounds. The ESS7 edition 2.3 release note on the ESS Data Portal (24 November 2023) says this edition adds `anweight` to the integrated file, so the script requires it. A missing `anweight` in ESS7 means an older edition.

## Notebooks and report

Not written yet. Their commands will be added here when they exist.

## Repository layout

- `src/ess_access/`: Python code (`verify_raw_data.py`: the raw-data check).
- `tests/`: tests, run on tiny synthetic `.sav` files written by the tests themselves.
- `data/`: raw and processed data, never committed.
- `doc/`: course documents (instructions, lectures, practicals, readings).
- `GLOSSARY.md`: the study's vocabulary.
