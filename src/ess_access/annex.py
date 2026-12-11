"""Annex tables of the report (issue #17), built from the exported tables only.

The report never copies a number by hand: each annex table is a Markdown file
written from a CSV of ``outputs/tables/`` and included by ``report.qmd``. Run
``uv run annex-tables`` after the notebooks have exported their tables; it reads
nothing else, so it needs no respondent-level data.

The vocabulary follows `GLOSSARY.md`.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
TABLES_DIR = REPO_ROOT / "outputs" / "tables"
MISSING = "—"
POOLED_AREAS = ("Comparison group", "ESS-19")
MAX_WIDTH = 30
# Dashes for the inset of a cell, so that the longest word still fits once it is padded.
CELL_PADDING = 3


def markdown_table(header: list[str], rows: list[list[str]]) -> str:
    """A Markdown pipe table.

    Pandoc sizes the columns of a long table by the dashes of the separator
    line. Each column gets the mean length of its cells, so that long text gets
    a wide column, capped at ``MAX_WIDTH`` so that it does not crush the others,
    and never less than its longest word plus the cell padding, so that no word
    is cut.
    """
    def width(cells: list[str]) -> int:
        mean = sum(len(cell) for cell in cells) / len(cells)
        longest_word = max(len(word) for cell in cells for word in cell.split() or [""])
        return max(3, longest_word + CELL_PADDING, round(min(mean, MAX_WIDTH)))

    widths = [width([row[i] for row in [header, *rows]]) for i in range(len(header))]
    lines = ["| " + " | ".join(header) + " |", "|" + "".join("-" * width + "|" for width in widths)]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def with_ci(estimate: float, low: float, high: float, digits: int = 2) -> str:
    """``estimate [low, high]``, rounded to ``digits``."""
    return f"{estimate:.{digits}f} [{low:.{digits}f}, {high:.{digits}f}]"


def odds_ratio_table(odds_ratios: pd.DataFrame, models: Mapping[str, str]) -> str:
    """Terms in rows, the ``models`` (model name → column label) in columns: odds ratio [95 % CI].

    A term absent from a model is shown as a dash, a term the model could not
    estimate (no case in the category) as "not estimable". The last two rows are
    the unweighted n of each model and how many of them have the outcome.
    """
    selected = odds_ratios[odds_ratios["model"].isin(models)]
    terms = list(dict.fromkeys(selected["term"]))
    columns = {name: selected[selected["model"] == name].set_index("term") for name in models}

    def cell(term: str, model: pd.DataFrame) -> str:
        if term not in model.index:
            return MISSING
        row = model.loc[term]
        if not row["estimable"]:
            return "not estimable"
        return with_ci(row["odds_ratio"], row["ci_low"], row["ci_high"])

    rows = [[term] + [cell(term, model) for model in columns.values()] for term in terms]
    rows.append(["Respondents (unweighted n)"] + [f"{int(m['n'].iloc[0]):,}" for m in columns.values()])
    rows.append(["… with the outcome"] + [f"{int(m['n_cases'].iloc[0]):,}" for m in columns.values()])
    return markdown_table(["Term", *models.values()], rows)


def _country_order(countries: pd.Index) -> list[str]:
    """Countries in alphabetical order, the pooled areas last."""
    pooled = [area for area in POOLED_AREAS if area in countries]
    return sorted(c for c in countries if c not in POOLED_AREAS) + pooled


def by_country_and_wave(table: pd.DataFrame, columns: Mapping[str, str], country: str = "cntry",
                        digits: int = 1) -> str:
    """One row per country, each of ``columns`` (column → label) for each wave side by side.

    Integer columns are printed with a thousands separator, text cells (already
    formatted, such as an estimate with its CI) as they are, the others with
    ``digits`` decimals; a country absent from a wave gets a dash.
    """
    waves = sorted(table["wave"].unique())
    wide = table.set_index([country, "wave"])

    def cell(value, column: str) -> str:
        if pd.isna(value):
            return MISSING
        if isinstance(value, str):
            return value
        if pd.api.types.is_integer_dtype(table[column]):
            return f"{int(value):,}"
        return f"{value:.{digits}f}"

    rows = []
    for name in _country_order(pd.Index(table[country].unique())):
        row = [name]
        for column in columns:
            for wave in waves:
                value = wide[column].get((name, wave))
                row.append(cell(value, column))
        rows.append(row)
    header = ["Country"] + [f"{label}, {wave}" for label in columns.values() for wave in waves]
    return markdown_table(header, rows)


def frame_table(frame: pd.DataFrame, columns: Mapping[str, str]) -> str:
    """The ``columns`` (column → label) of ``frame``, one row per row, every cell as text."""
    rows = [[MISSING if pd.isna(value) else str(value) for value in row]
            for row in frame[list(columns)].itertuples(index=False)]
    return markdown_table(list(columns.values()), rows)


def _estimates(table: pd.DataFrame, index: list[str], digits: int = 1) -> pd.DataFrame:
    """``table`` (an estimate table of ``estimate.py``) with one text column per indicator: estimate [95 % CI].

    The rows keep the order in which they first appear in ``table``.
    """
    cells = table.assign(cell=[with_ci(e, lo, hi, digits)
                               for e, lo, hi in zip(table["estimate"], table["ci_low"], table["ci_high"])])
    order = pd.MultiIndex.from_frame(table[index].drop_duplicates())
    return cells.pivot(index=index, columns="indicator", values="cell").reindex(order).reset_index()


# The H2 and H3 models, by annex table: model name in the exported CSV → column label.
H2_MAIN = {
    "waiting_barrier, ESS-19, 2023, with Healthcare need": "Waiting, ESS-19",
    "waiting_barrier, FR, 2023, with Healthcare need": "Waiting, FR",
    "cost_barrier, ESS-19, 2023, with Healthcare need": "Cost, ESS-19",
    "cost_barrier, FR, 2023, with Healthcare need": "Cost, FR",
}
ELABORATION = {
    "unmet_healthcare_need, ESS-19, 2023, without Healthcare need": "Unmet healthcare need, without",
    "unmet_healthcare_need, ESS-19, 2023, with Healthcare need": "Unmet healthcare need, with",
    "waiting_barrier, ESS-19, 2023, without Healthcare need": "Waiting, without",
    "waiting_barrier, ESS-19, 2023, with Healthcare need": "Waiting, with",
}
ELABORATION_FR = {name.replace("ESS-19", "FR"): label for name, label in ELABORATION.items()}
H2_POOLED = {
    "waiting_barrier, ESS-19, 2014 + 2023, with Healthcare need": "Waiting, ESS-19",
    "waiting_barrier, FR, 2014 + 2023, with Healthcare need": "Waiting, FR",
    "cost_barrier, ESS-19, 2014 + 2023, with Healthcare need": "Cost, ESS-19",
    "cost_barrier, FR, 2014 + 2023, with Healthcare need": "Cost, FR",
}
H3_MODELS = {
    f"{outcome}_barrier, {area}, {wave}, with Healthcare need, H3 controls": f"{label}, {area} {wave}"
    for area in ("ESS-19", "FR") for outcome, label in (("geographic", "Geographic"), ("waiting", "Waiting"))
    for wave in (2014, 2023)
}


def annex_tables() -> dict[str, str]:
    """Every annex table, as Markdown, by the file name it is written to."""
    def read(name: str) -> pd.DataFrame:
        return pd.read_csv(TABLES_DIR / name)

    counts = read("unweighted_counts_unmet_healthcare_need_barriers.csv")
    non_response = read("income_non_response.csv")
    h2 = read("h2_odds_ratios.csv")
    h3 = read("h3_odds_ratios.csv")
    area = read("h3_prevalence_by_area.csv")
    country = read("h4_country_composition.csv")
    robustness = read("robustness.csv")
    benchmark = read("robustness_benchmark.csv")

    area_cells = _estimates(area, ["area", "wave", "group", "level"])
    area_cells = area_cells.sort_values(["area", "wave"], ascending=[False, True], kind="stable")
    benchmark_cells = _estimates(benchmark, ["measure", "area", "wave"])
    return {
        "annex_counts.md": by_country_and_wave(counts, {
            "respondents": "Respondents", "unmet_healthcare_need": "Unmet healthcare need",
            "cost_barrier": "Cost", "waiting_barrier": "Waiting", "geographic_barrier": "Geographic"}),
        "annex_income_non_response.md": by_country_and_wave(non_response, {
            "respondents": "Respondents", "income_not_declared_pct": "Not declared (%)"}),
        "annex_h2_main.md": odds_ratio_table(h2, H2_MAIN),
        "annex_h2_elaboration.md": odds_ratio_table(h2, ELABORATION),
        "annex_h2_elaboration_fr.md": odds_ratio_table(h2, ELABORATION_FR),
        "annex_h2_pooled.md": odds_ratio_table(h2, H2_POOLED),
        "annex_h2_interaction_tests.md": frame_table(read("h2_interaction_tests.csv"), {
            "model": "Model", "chi2": "Wald χ²", "df": "df", "p_value": "p"}),
        "annex_h3_models.md": odds_ratio_table(h3, H3_MODELS),
        "annex_h3_prevalence.md": frame_table(area_cells, {
            "area": "Area", "wave": "Wave", "level": "Where the respondent lives",
            "geographic_barrier": "Geographic barrier (%)", "waiting_barrier": "Waiting barrier (%)"}),
        "annex_h4_countries.md": by_country_and_wave(
            _estimates(country, ["area", "wave"]).merge(
                country.groupby(["area", "wave"], as_index=False)["n"].first(), on=["area", "wave"]),
            {"cost_barrier": "Cost", "waiting_barrier": "Waiting", "n": "n"}, country="area"),
        "annex_robustness.md": frame_table(robustness, {
            "check": "Check", "hypothesis": "Hypothesis", "scope": "Scope", "baseline_verdict": "Main verdict",
            "check_verdict": "Check verdict", "check_figures": "Figures under the check"}),
        "annex_benchmark.md": frame_table(benchmark_cells, {
            "measure": "Measure", "area": "Benchmark", "wave": "Wave",
            "cost_barrier": "Cost barrier (%)", "waiting_barrier": "Waiting barrier (%)"}),
    }


def main() -> None:
    """Write every annex table next to the CSVs it comes from."""
    for name, table in annex_tables().items():
        (TABLES_DIR / name).write_text(table, encoding="utf-8")
        print(f"Wrote {(TABLES_DIR / name).relative_to(REPO_ROOT)}")
