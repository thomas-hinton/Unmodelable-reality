"""Tests for the annex tables (issue #17): exported CSVs turned into Markdown tables for the report."""

import pandas as pd

from ess_access.annex import by_country_and_wave, markdown_table, odds_ratio_table


def without_separator(table: str) -> list[str]:
    """The lines of a Markdown table, its header separator left out."""
    lines = table.splitlines()
    assert set(lines[1]) == {"|", "-"}
    return lines[:1] + lines[2:]


def odds_ratios():
    """Two models in the shape of outputs/tables/h2_odds_ratios.csv; one term is not estimable in the second."""
    rows = [
        ("waiting, FR", "intercept", 0.0623, 0.0437, 0.0888, True, 1750, 265),
        ("waiting, FR", "income_quintile: Q5", 0.7776, 0.4545, 1.3305, True, 1750, 265),
        ("cost, FR", "intercept", 0.02, 0.01, 0.04, True, 1750, 19),
        ("cost, FR", "income_quintile: Q5", None, None, None, False, 1750, 19),
        ("cost, FR", "education: high", 1.1413, 0.2069, 6.2966, True, 1750, 19),
    ]
    return pd.DataFrame(rows, columns=["model", "term", "odds_ratio", "ci_low", "ci_high", "estimable", "n",
                                       "n_cases"])


def test_odds_ratio_table_puts_terms_in_rows_and_models_in_columns_with_their_confidence_intervals():
    table = odds_ratio_table(odds_ratios(), {"waiting, FR": "Waiting", "cost, FR": "Cost"})
    assert without_separator(table) == [
        "| Term | Waiting | Cost |",
        "| intercept | 0.06 [0.04, 0.09] | 0.02 [0.01, 0.04] |",
        "| income_quintile: Q5 | 0.78 [0.45, 1.33] | not estimable |",
        "| education: high | — | 1.14 [0.21, 6.30] |",
        "| Respondents (unweighted n) | 1,750 | 1,750 |",
        "| … with the outcome | 265 | 19 |",
    ]


def test_odds_ratio_table_keeps_only_the_models_asked_for_in_the_order_given():
    table = odds_ratio_table(odds_ratios(), {"cost, FR": "Cost"})
    assert table.splitlines()[0] == "| Term | Cost |"
    assert "| intercept | 0.02 [0.01, 0.04] |" in table.splitlines()


def test_by_country_and_wave_sets_the_waves_side_by_side_and_marks_a_missing_country_wave():
    # Estonia 2014 has no income data (facts note, point 7): its row is missing from the export.
    rates = pd.DataFrame({
        "cntry": ["FR", "ESS-19", "EE", "FR", "ESS-19"],
        "wave": [2014, 2014, 2023, 2023, 2023],
        "income_not_declared_pct": [6.2, 15.9, 8.8, 10.8, 16.8],
    })
    table = by_country_and_wave(rates, {"income_not_declared_pct": "Income not declared (%)"})
    assert without_separator(table) == [
        "| Country | Income not declared (%), 2014 | Income not declared (%), 2023 |",
        "| EE | — | 8.8 |",
        "| FR | 6.2 | 10.8 |",
        "| ESS-19 | 15.9 | 16.8 |",
    ]


def test_by_country_and_wave_keeps_cells_already_formatted_with_their_confidence_interval():
    composition = pd.DataFrame({
        "area": ["FR", "FR"],
        "wave": [2014, 2023],
        "cost_barrier": ["24.0 [18.6, 29.4]", "6.1 [3.3, 8.9]"],
    })
    table = by_country_and_wave(composition, {"cost_barrier": "Cost barrier"}, country="area")
    assert table.splitlines()[-1] == "| FR | 24.0 [18.6, 29.4] | 6.1 [3.3, 8.9] |"


def test_columns_of_long_text_get_wider_than_columns_of_short_words_but_never_narrower_than_a_word():
    # Pandoc sizes the columns of a long table by the dashes of the separator line.
    figures = "Cost barrier 4.5 [3.4, 5.6] -> 1.2 [0.6, 1.7] %, Waiting barrier 9.0 [7.3, 10.8] -> 14.5 [12.6, 16.5] %"
    table = markdown_table(["Hypothesis", "Verdict", "Figures"], [
        ["H1", "confirmed", figures],
        ["H1", "nuanced", figures],
        ["H1 criterion on the benchmark (Composition)", "refuted", figures],
    ])
    hypothesis, verdict, figures_column = (len(dashes) for dashes in table.splitlines()[1].strip("|").split("|"))
    assert verdict >= len("confirmed")
    assert hypothesis >= len("(Composition)")
    assert figures_column > 1.5 * hypothesis
    assert figures_column > 1.5 * verdict
