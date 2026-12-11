"""Preparation: from the raw ESS7 and ESS11 files to the harmonised analysis dataset.

The analysis dataset has one row per respondent per wave, for the ESS-19 only.
It carries the Unmet healthcare need, the Barriers, the Healthcare need controls,
the social-position variables (income quintile, education, urban/rural, age group
and the other controls), the weights, the design variables and the
data-collection mode. The rules follow `docs/ess-data-facts.md`;
the vocabulary follows `GLOSSARY.md`.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

from ess_access.verify_raw_data import (
    DEFAULT_RAW_DIR, DESIGN_VARIABLES, ESS7, ESS11, ESS_19, JOIN_KEYS, sav_files_in,
)

# ESS round -> wave label used in the analysis.
WAVES = {7: 2014, 11: 2023}

REASON_ITEMS = ("medtrnp", "medtrnt", "medtroc", "medtrnl", "medtrwl", "medtrnaa", "medtroth")

# Each Barrier and the reason items it is made of: a respondent has the Barrier if
# any of its items is marked (card codes in docs/ess-data-facts.md, point 1).
BARRIER_ITEMS = {
    "cost_barrier": ("medtrnp",),
    "waiting_barrier": ("medtrwl", "medtrnaa"),
    "geographic_barrier": ("medtrnl",),
    "supply_barrier": ("medtrwl", "medtrnaa", "medtrnl"),
}

# Single reason items kept as their own flags: the patient-side reasons, the two
# halves of the Waiting barrier (for robustness) and "Other".
SINGLE_ITEMS = {
    "time_off_work": "medtrnt",
    "other_commitments": "medtroc",
    "waiting_list": "medtrwl",
    "no_appointment": "medtrnaa",
    "other_reason": "medtroth",
}


# Valid values per variable (docs/ess-data-facts.md, point 1). Everything else is
# a missing-value code and becomes NaN. The .sav files declare most codes as SPSS
# user-missing, so reading already turns them into NaN; this rule also covers
# codes that are not declared, and eisced 0 / 55, which are not levels.
VALID_VALUES: dict[str, range | tuple[int, ...]] = {
    "medtrun": (1, 2),
    "medtrnu": (1, 2),
    **{item: (0, 1) for item in (*REASON_ITEMS, "medtrref", "medtrdk", "medtrna")},
    "health": range(1, 6),
    "hlthhmp": (1, 2, 3),
    **{item: (0, 1) for item in ("dshltgp", "dshltms", "dshltref", "dshltdk", "dshltna")},
    "hinctnta": range(1, 11),
    "hincfel": range(1, 5),
    "eisced": range(1, 8),
    "mnactic": range(1, 10),
    "agea": range(14, 120),
    "gndr": (1, 2),
    "domicil": range(1, 6),
    "brncntr": (1, 2),
}

# Covariates carried as they are, once cleaned: Healthcare need, social position, controls.
COVARIATES = ("health", "hlthhmp", "dshltgp", "dshltms", "hinctnta", "hincfel", "eisced",
              "mnactic", "agea", "gndr", "domicil", "brncntr")

INDICATORS = ("unmet_healthcare_need", *BARRIER_ITEMS, *SINGLE_ITEMS, "did_not_need_care")
WEIGHTS = ("anweight", "pspwght", "pweight", "dweight")
DESIGN = (*DESIGN_VARIABLES, "design_info_missing")
MODE = ("collection_mode", "mode_changed", "video_interview")

# Social position derived from the covariates (docs/ess-data-facts.md, points 7 to 9).
SOCIAL_POSITION = ("income_quintile", "subjective_income", "education", "area", "age_group", "gender",
                   "main_activity", "born_in_country")

# The columns of the analysis dataset, in order.
ANALYSIS_COLUMNS = ("cntry", "idno", "essround", "wave", *INDICATORS, *COVARIATES,
                    "income_not_available", *SOCIAL_POSITION, *WEIGHTS, *DESIGN, *MODE)


def clean_missing_codes(frame: pd.DataFrame) -> pd.DataFrame:
    """Turn every value outside a variable's valid values into NaN.

    ``dshltgp`` and ``dshltms`` come from a code-all-that-apply question: they are
    0 for a respondent who did not answer it, so they become NaN when refusal,
    don't know or no answer is marked.
    """
    for variable, valid in VALID_VALUES.items():
        frame[variable] = frame[variable].where(frame[variable].isin(list(valid)))
    unanswered = (frame[["dshltref", "dshltdk", "dshltna"]] == 1).any(axis=1)
    frame.loc[unanswered, ["dshltgp", "dshltms"]] = np.nan
    return frame


# Data-collection mode per country and wave (docs/ess-data-facts.md, point 3,
# from DDR7 item 37 and CDR11). ESS7: face to face everywhere, on paper (PAPI) in
# four countries. ESS11: face to face everywhere, with video interviews added in
# seven countries.
PAPI_IN_ESS7 = frozenset({"ES", "IL", "LT", "PL"})
VIDEO_ADDED_IN_ESS11 = frozenset({"CH", "FI", "FR", "GB", "NL", "NO", "SE"})

# The countries whose mode changed between the waves: video interviews were added.
# The PAPI -> CAPI switch changes the instrument, not the mode, so it does not count.
MODE_CHANGED = VIDEO_ADDED_IN_ESS11


def collection_mode(wave: int, cntry: str) -> str:
    if wave == WAVES[7]:
        return "face to face (PAPI)" if cntry in PAPI_IN_ESS7 else "face to face (CAPI)"
    return "face to face + video" if cntry in VIDEO_ADDED_IN_ESS11 else "face to face"


def add_mode(frame: pd.DataFrame) -> pd.DataFrame:
    """Country-wave collection mode, mode-change flag, and per-respondent video interviews.

    ESS11 records each respondent's mode in ``mode`` (1 face to face, 2 video,
    9 not available); ESS7 has no ``mode`` and every interview was face to face.
    """
    frame["collection_mode"] = [collection_mode(w, c) for w, c in zip(frame["wave"], frame["cntry"])]
    frame["mode_changed"] = frame["cntry"].isin(MODE_CHANGED)
    video = frame["mode"].map({1: 0.0, 2: 1.0})
    frame["video_interview"] = video.where(frame["wave"] != WAVES[7], 0.0)
    return frame


# Raw columns read from the files. psu, stratum and mode are read where they exist:
# ESS7 has none of them (its psu and stratum are in the SDDF).
RAW_COLUMNS = (*JOIN_KEYS, "essround", *VALID_VALUES, *WEIGHTS)
RAW_COLUMNS_IF_PRESENT = (*DESIGN_VARIABLES, "mode")


def read_single_sav(folder: Path, columns: tuple[str, ...],
                    if_present: tuple[str, ...] = ()) -> pd.DataFrame:
    """Read ``columns`` (and ``if_present`` where they exist) from the one .sav file in ``folder``.

    Declared missing codes come back as NaN.
    """
    files = sav_files_in(folder)
    if len(files) != 1:
        raise FileNotFoundError(f"expected exactly one .sav file in {folder}, found {len(files)}; "
                                "run `uv run verify-raw-data`")
    _, meta = pyreadstat.read_sav(str(files[0]), metadataonly=True)
    missing = [c for c in columns if c not in meta.column_names]
    if missing:
        raise KeyError(f"{files[0].name} lacks {', '.join(missing)}; run `uv run verify-raw-data`")
    wanted = [*columns, *(c for c in if_present if c in meta.column_names)]
    frame, _ = pyreadstat.read_sav(str(files[0]), usecols=wanted, apply_value_formats=False)
    return frame


def keep_ess19(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.assign(cntry=frame["cntry"].astype(str).str.strip())
    return frame[frame["cntry"].isin(ESS_19)].copy()


def load_wave(raw_dir: Path, essround: int) -> pd.DataFrame:
    spec = {7: ESS7, 11: ESS11}[essround]
    frame = keep_ess19(read_single_sav(spec.folder(raw_dir, "data"), RAW_COLUMNS, RAW_COLUMNS_IF_PRESENT))
    frame["wave"] = frame["essround"].map(WAVES)
    return clean_missing_codes(frame)


def add_ess7_design(ess7: pd.DataFrame, raw_dir: Path) -> pd.DataFrame:
    """Attach psu and stratum from the ESS7 SDDF, matched on country + respondent id.

    From round 9 on they are in the integrated file; for rounds 7 and 8 they are
    only in the SDDF (ESS weighting guide, section 4.1).
    """
    sddf = keep_ess19(read_single_sav(ESS7.folder(raw_dir, "sddf"), (*JOIN_KEYS, *DESIGN_VARIABLES)))
    return ess7.drop(columns=list(DESIGN_VARIABLES), errors="ignore").merge(
        sddf, how="left", on=list(JOIN_KEYS), validate="many_to_one")


def flag_missing_design(frame: pd.DataFrame) -> pd.DataFrame:
    """Flag the country-waves where some respondent has no psu or stratum."""
    lacking = frame[list(DESIGN_VARIABLES)].isna().any(axis=1)
    frame["design_info_missing"] = lacking.groupby([frame["wave"], frame["cntry"]]).transform("any")
    return frame


def add_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    medtrun = frame["medtrun"]
    unmet = pd.Series(np.nan, index=frame.index)
    unmet[medtrun == 1] = 1.0
    unmet[medtrun == 2] = 0.0
    frame["unmet_healthcare_need"] = unmet

    # Reasons are known only for respondents with an Unmet healthcare need who
    # marked at least one substantive reason; the others marked only
    # refusal / don't know / no answer, so their reasons are unknown.
    reasons_known = (frame[list(REASON_ITEMS)] == 1).any(axis=1)

    def barrier(items: list[str]) -> pd.Series:
        """Barrier rule: 0 without an Unmet healthcare need, else 1 if an item is marked."""
        marked = (frame[items] == 1).any(axis=1).astype(float)
        value = pd.Series(np.nan, index=frame.index)
        value[unmet == 0] = 0.0
        known = (unmet == 1) & reasons_known
        value[known] = marked[known]
        return value

    for column, items in BARRIER_ITEMS.items():
        frame[column] = barrier(list(items))
    for column, item in SINGLE_ITEMS.items():
        frame[column] = barrier([item])

    # medtrnu (E16 / D16) is used only among medtrun = 2: 2 "did not need care"
    # against 1 "were able to get the care needed".
    did_not_need = frame["medtrnu"].map({2: 1.0, 1: 0.0})
    frame["did_not_need_care"] = did_not_need.where(unmet == 0)
    return frame


def flag_income_not_available(frame: pd.DataFrame) -> pd.DataFrame:
    """Flag the country-waves with no income data at all (decision 3 of the facts note).

    Estonia ESS7: the ESS omitted ``hinctnta`` from the integrated file. That is
    income "not available", distinct from income "not declared" (77 / 88 / 99) by
    a respondent, which is missing only for that respondent.
    """
    no_income = frame["hinctnta"].isna()
    frame["income_not_available"] = no_income.groupby([frame["wave"], frame["cntry"]]).transform("all")
    return frame


INCOME_NOT_DECLARED = "not declared"
INCOME_NOT_AVAILABLE = "not available"
INCOME_QUINTILES = ("Q1", "Q2", "Q3", "Q4", "Q5", INCOME_NOT_DECLARED, INCOME_NOT_AVAILABLE)

# hincfel -> feeling about household income, for the income robustness check (issue #13):
# far less non-response than hinctnta, and present for Estonia 2014. The bottom
# category comes first, as the reference of the models (as Q1 is for the quintiles).
SUBJECTIVE_INCOME = {4: "very difficult", 3: "difficult", 2: "coping", 1: "living comfortably"}
SUBJECTIVE_INCOME_LEVELS = (*SUBJECTIVE_INCOME.values(), INCOME_NOT_DECLARED)


# eisced -> three education levels (point 9): below upper secondary, upper secondary
# and post-secondary non-tertiary, tertiary. 0 and 55 are already missing.
EDUCATION_LEVELS = {1: "low", 2: "low", 3: "medium", 4: "medium", 5: "medium", 6: "high", 7: "high"}

# domicil -> urban / rural (point 8): rural = country village + farm or home in countryside.
AREAS = {1: "urban", 2: "urban", 3: "urban", 4: "rural", 5: "rural"}
# The five domicil categories, for the descriptive tables of H3 (issue #11).
DOMICILE = {1: "big city", 2: "suburbs or outskirts of a big city", 3: "town or small city",
            4: "country village", 5: "farm or home in the countryside"}

# agea -> age groups, with an open top group because ESS11 ages are top-coded at 90
# (point 1). The two Dutch ESS7 respondents aged 14 fall in "under 30".
AGE_GROUPS = ("under 30", "30-44", "45-59", "60-74", "75+")
AGE_GROUP_BOUNDS = (0, 30, 45, 60, 75, np.inf)

# Labels for the other controls, from the ESS value labels.
GENDERS = {1: "male", 2: "female"}
MAIN_ACTIVITIES = {
    1: "paid work", 2: "education", 3: "unemployed, looking for job",
    4: "unemployed, not looking for job", 5: "permanently sick or disabled", 6: "retired",
    7: "community or military service", 8: "housework, looking after children, others", 9: "other",
}
BORN_IN_COUNTRY = {1: "yes", 2: "no"}


def as_categories(values: pd.Series, categories: tuple[str, ...], ordered: bool = False) -> pd.Series:
    """A categorical restricted to ``categories``, in that order; any other value becomes missing."""
    return pd.Series(pd.Categorical(values, categories=list(categories), ordered=ordered),
                     index=values.index)


def code_labels(codes: pd.Series, labels: dict[int, str], ordered: bool = False) -> pd.Series:
    """Map ESS codes to ``labels`` as a categorical, in code order; other codes become missing."""
    return as_categories(codes.map(labels), tuple(dict.fromkeys(labels.values())), ordered)


def add_social_position(frame: pd.DataFrame) -> pd.DataFrame:
    """Derive the social-position variables used for the social gradient.

    Income quintiles pair the national ``hinctnta`` deciles (1-2 -> Q1, ..., 9-10 -> Q5).
    A respondent without a decile is kept, in "not declared", because income
    non-response is socially patterned; in the country-waves where the ESS gives
    no income at all (``income_not_available``), the category is "not available".
    ``subjective_income`` labels ``hincfel`` (feeling about household income), with
    its own "not declared"; it has no country-wave gap.
    """
    quintile = ("Q" + ((frame["hinctnta"] + 1) // 2).astype("Int64").astype(str)).where(
        frame["hinctnta"].notna(), INCOME_NOT_DECLARED)
    quintile = quintile.where(~frame["income_not_available"], INCOME_NOT_AVAILABLE)
    frame["income_quintile"] = as_categories(quintile, INCOME_QUINTILES)
    frame["subjective_income"] = as_categories(
        frame["hincfel"].map(SUBJECTIVE_INCOME).fillna(INCOME_NOT_DECLARED), SUBJECTIVE_INCOME_LEVELS)
    frame["education"] = code_labels(frame["eisced"], EDUCATION_LEVELS, ordered=True)
    frame["area"] = code_labels(frame["domicil"], AREAS)
    frame["age_group"] = pd.cut(frame["agea"], AGE_GROUP_BOUNDS, right=False, labels=list(AGE_GROUPS),
                                ordered=True)
    frame["gender"] = code_labels(frame["gndr"], GENDERS)
    frame["main_activity"] = code_labels(frame["mnactic"], MAIN_ACTIVITIES)
    frame["born_in_country"] = code_labels(frame["brncntr"], BORN_IN_COUNTRY)
    return frame


def build_analysis_dataset(raw_dir: Path = DEFAULT_RAW_DIR) -> pd.DataFrame:
    """Build the analysis dataset from the raw files in ``raw_dir``."""
    ess7 = add_ess7_design(load_wave(raw_dir, 7), raw_dir)
    stacked = pd.concat([ess7, load_wave(raw_dir, 11)], ignore_index=True)
    dataset = (stacked
               .pipe(add_indicators)
               .pipe(flag_income_not_available)
               .pipe(add_social_position)
               .pipe(flag_missing_design)
               .pipe(add_mode))
    return dataset[list(ANALYSIS_COLUMNS)].reset_index(drop=True)


# Indicators counted in the count table: the Barriers, then the single items.
COUNTED = (*BARRIER_ITEMS, *SINGLE_ITEMS)
ESS19_TOTAL = "ESS-19"


def by_country_with_ess19_totals(counts: pd.DataFrame) -> pd.DataFrame:
    """Sum ``counts`` (one row per respondent, with cntry and wave) by country and wave.

    One row per country and wave in ESS-19 order, then one ESS-19 row per wave;
    every summed column comes back as integers.
    """
    by_country = counts.groupby(["wave", "cntry"]).sum().reset_index()
    by_country["order"] = by_country["cntry"].map({c: i for i, c in enumerate(ESS_19)})
    totals = counts.drop(columns="cntry").groupby("wave").sum().reset_index()
    totals["cntry"] = ESS19_TOTAL
    totals["order"] = len(ESS_19)
    table = pd.concat([by_country, totals]).sort_values(["wave", "order"])
    value_columns = [c for c in counts.columns if c not in ("cntry", "wave")]
    table[value_columns] = table[value_columns].astype(int)
    return table[["cntry", "wave", *value_columns]].reset_index(drop=True)


def count_table(dataset: pd.DataFrame) -> pd.DataFrame:
    """Unweighted counts by country and wave, before any interpretation.

    One row per country and wave, then one ESS-19 row per wave. Columns: the
    respondents; those whose Unmet healthcare need is missing; those with an
    Unmet healthcare need; among them, those whose reasons are unknown (only
    refusal / don't know / no answer marked); then the number of respondents
    citing each Barrier and single item. A respondent citing several reasons
    counts in each.
    """
    counts = pd.DataFrame({
        "cntry": dataset["cntry"],
        "wave": dataset["wave"],
        "respondents": 1,
        "unmet_healthcare_need_missing": dataset["unmet_healthcare_need"].isna(),
        "unmet_healthcare_need": dataset["unmet_healthcare_need"] == 1,
        # The reasons are unknown when the Unmet healthcare need is known but a Barrier is not.
        "barriers_unknown": (dataset["unmet_healthcare_need"] == 1) & dataset["cost_barrier"].isna(),
        **{column: dataset[column] == 1 for column in COUNTED},
    })
    return by_country_with_ess19_totals(counts)


def income_non_response_table(dataset: pd.DataFrame) -> pd.DataFrame:
    """Unweighted income non-response by country and wave, for the annexes.

    One row per country and wave, then one ESS-19 row per wave: the number of
    countries the row covers, the respondents, those whose income is "not
    declared" (refusal, don't know or no answer to ``hinctnta``) and their
    percentage. The country-waves where income is "not available" (Estonia ESS7)
    are left out, rows and ESS-19 totals alike (decision 3 of the facts note), so
    the 2014 total covers 18 countries.
    """
    available = dataset[~dataset["income_not_available"]]
    counts = pd.DataFrame({
        "cntry": available["cntry"],
        "wave": available["wave"],
        "respondents": 1,
        "income_not_declared": available["income_quintile"] == INCOME_NOT_DECLARED,
    })
    table = by_country_with_ess19_totals(counts)
    countries = available.groupby("wave")["cntry"].nunique()
    table.insert(2, "countries", table["wave"].map(countries).where(table["cntry"] == ESS19_TOTAL, 1))
    table["income_not_declared_pct"] = (100 * table["income_not_declared"] / table["respondents"]).round(1)
    return table


DEFAULT_PROCESSED_DIR = DEFAULT_RAW_DIR.parent / "processed"
ANALYSIS_DATASET_FILE = "analysis_dataset.parquet"


def write_analysis_dataset(dataset: pd.DataFrame, processed_dir: Path = DEFAULT_PROCESSED_DIR) -> Path:
    """Write the analysis dataset to the (gitignored) processed-data folder; return its path."""
    processed_dir.mkdir(parents=True, exist_ok=True)
    path = processed_dir / ANALYSIS_DATASET_FILE
    dataset.to_parquet(path, index=False)
    return path
