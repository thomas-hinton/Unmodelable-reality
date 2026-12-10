# Raw ESS data (not committed)

Everything in this folder except this README is gitignored. Put the files downloaded from the ESS portal here, in this layout:

```
data/raw/
├── ess7/
│   ├── data/   ESS7 integrated file, edition 2.3, SPSS .sav (exactly one .sav)
│   ├── sddf/   ESS7 SDDF (sample design data file), SPSS .sav (exactly one .sav)
│   └── docs/   ESS7 documentation + ESS weighting guide (list in the root README)
└── ess11/
    ├── data/   ESS11 integrated file, edition 4.2, SPSS .sav (exactly one .sav)
    ├── sddf/   empty: ESS11 edition 4.2 already holds psu/stratum
    └── docs/   ESS11 documentation + ESS weighting guide (list in the root README)
```

Then run `uv run verify-raw-data` from the repository root. See the root `README.md`.
