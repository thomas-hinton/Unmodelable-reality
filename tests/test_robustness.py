"""Tests for the robustness checks (issue #13), run on small synthetic analysis datasets.

The checks rerun the hypotheses on a changed dataset; these tests check the
changes themselves and the robustness table that compares the verdicts.
"""

import pandas as pd
import pytest

from ess_access.estimate import H2Verdict, h1_verdict, h4_verdict
from ess_access.robustness import (HIGH_VIDEO_SHARE, benchmark_table, compare, compare_all, h1_verdicts,
                                   robustness_table, waiting_barrier_as, without_countries, without_video_interviews)
from ess_access.verify_raw_data import ESS_19


def respondents():
    """France and Norway, both waves; one French 2023 respondent was interviewed by video."""
    return pd.DataFrame([
        {"cntry": "FR", "wave": 2014, "waiting_barrier": 1.0, "waiting_list": 0.0, "video_interview": 0.0},
        {"cntry": "FR", "wave": 2023, "waiting_barrier": 1.0, "waiting_list": 1.0, "video_interview": 1.0},
        {"cntry": "FR", "wave": 2023, "waiting_barrier": 0.0, "waiting_list": 0.0, "video_interview": 0.0},
        {"cntry": "NO", "wave": 2014, "waiting_barrier": 0.0, "waiting_list": 0.0, "video_interview": 0.0},
        {"cntry": "NO", "wave": 2023, "waiting_barrier": 1.0, "waiting_list": 1.0, "video_interview": 0.0},
    ])


def test_the_waiting_barrier_can_be_replaced_by_one_of_its_items_without_touching_the_dataset():
    data = respondents()
    changed = waiting_barrier_as(data, "waiting_list")
    assert changed["waiting_barrier"].tolist() == [0.0, 1.0, 0.0, 0.0, 1.0]
    assert data["waiting_barrier"].tolist() == [1.0, 1.0, 0.0, 0.0, 1.0]


def test_video_interviews_leave_every_base_but_stay_in_the_sample_for_the_variance():
    # Dropping the rows would leave strata with a single psu (Finland 2023): the video interviews
    # are kept, with every indicator missing, so they fall out of every base, as a domain.
    data = respondents().assign(unmet_healthcare_need=1.0, cost_barrier=0.0)
    kept = without_video_interviews(data)
    assert len(kept) == 5
    video = kept["video_interview"] == 1
    for indicator in ("unmet_healthcare_need", "cost_barrier", "waiting_barrier", "waiting_list"):
        assert kept.loc[video, indicator].isna().all()
        assert kept.loc[~video, indicator].tolist() == data.loc[~video, indicator].tolist()
    assert data["waiting_barrier"].notna().all()


def test_the_countries_with_a_sizeable_share_of_video_interviews_can_be_dropped():
    # Facts note, decision 4: NO, FI and SE (10 % of interviews or more by video); France is kept.
    assert set(HIGH_VIDEO_SHARE) == {"NO", "FI", "SE"}
    kept = without_countries(respondents(), HIGH_VIDEO_SHARE)
    assert set(kept["cntry"]) == {"FR"}
    assert len(kept) == 3


def h1_of(waiting_2023):
    """The H1 verdict of France: the Cost barrier falls from 4.5 % to 1.2 %, the Waiting barrier
    moves from 9.0 % to ``waiting_2023``, each CI one point wide on either side."""
    cells = {("cost_barrier", 2014): 4.5, ("cost_barrier", 2023): 1.2,
             ("waiting_barrier", 2014): 9.0, ("waiting_barrier", 2023): waiting_2023}
    table = pd.DataFrame([{"area": "FR", "indicator": indicator, "wave": wave, "estimate": estimate,
                           "ci_low": estimate - 1, "ci_high": estimate + 1, "n": 1800}
                          for (indicator, wave), estimate in cells.items()])
    return h1_verdict(table, "FR")


def test_a_check_that_keeps_the_verdict_says_so_with_the_figures_of_both():
    row = compare("1a. Waiting barrier = waiting list alone", "H1", "FR", h1_of(14.5), h1_of(12.0))
    assert (row["baseline_verdict"], row["check_verdict"], row["same_verdict"]) == ("confirmed", "confirmed", True)
    # H1 rests on non-overlapping CIs, so they are part of the figures.
    assert row["baseline_figures"] == ("Cost barrier 4.5 [3.5, 5.5] -> 1.2 [0.2, 2.2] %, "
                                       "Waiting barrier 9.0 [8.0, 10.0] -> 14.5 [13.5, 15.5] %")
    assert row["check_figures"].endswith("Waiting barrier 9.0 [8.0, 10.0] -> 12.0 [11.0, 13.0] %")


def test_a_check_that_changes_the_verdict_says_so():
    # The Waiting barrier no longer rises beyond its CI: only the Cost barrier movement is left.
    row = compare("1b", "H1", "FR", h1_of(14.5), h1_of(9.5))
    assert (row["check_verdict"], row["same_verdict"]) == ("nuanced", False)


def test_h2_and_h4_verdicts_are_compared_on_their_odds_ratio_and_spearman_r():
    h2 = compare("2", "H2", "ESS-19 2023", H2Verdict("m", "refuted", 0.95, 0.75, 1.20, 29876),
                 H2Verdict("m", "confirmed", 0.62, 0.50, 0.77, 30100, "subjective_income: living comfortably"))
    assert h2["baseline_figures"] == "OR income_quintile: Q5 0.95 [0.75, 1.20], n = 29,876"
    assert h2["check_figures"] == "OR subjective_income: living comfortably 0.62 [0.50, 0.77], n = 30,100"
    assert not h2["same_verdict"]

    countries = ESS_19[:4]
    table = pd.DataFrame([{"area": cntry, "wave": 2023, "indicator": indicator, "estimate": share, "n": 50}
                          for cntry, cost, waiting in zip(countries, (5, 10, 15, 20), (40, 30, 20, 10))
                          for indicator, share in (("cost_barrier", cost), ("waiting_barrier", waiting))])
    h4 = compare("3", "H4", "2023", h4_verdict(table, 2023), h4_verdict(table, 2023))
    assert h4["check_figures"] == "Spearman r = -1.00 across 4 countries (p = 0.00)"


def test_the_robustness_table_has_one_row_per_check_and_hypothesis():
    table = robustness_table([compare("1a", "H1", "FR", h1_of(14.5), h1_of(12.0)),
                              compare("1b", "H1", "FR", h1_of(14.5), h1_of(9.5))])
    assert list(table.columns) == ["check", "hypothesis", "scope", "baseline_verdict", "check_verdict",
                                   "same_verdict", "baseline_figures", "check_figures"]
    assert table["same_verdict"].tolist() == [True, False]


def test_only_verdicts_of_one_hypothesis_can_be_compared():
    with pytest.raises(TypeError, match="H1Verdict.*H2Verdict"):
        compare("x", "H1", "FR", h1_of(14.5), H2Verdict("m", "refuted", 0.95, 0.75, 1.20, 29876))


def test_each_verdict_of_a_hypothesis_is_compared_with_its_scope_and_the_one_that_gives_the_verdict_is_marked():
    h1 = {"FR": h1_of(14.5), "ESS-19": h1_of(14.5)}
    h2 = {"ESS-19": H2Verdict("m", "refuted", 0.95, 0.75, 1.20, 1), "FR": H2Verdict("m", "refuted", 0.8, 0.5, 1.3, 1)}
    assert [row["scope"] for row in compare_all("c", "H1", h1, h1)] == ["France", "ESS-19"]
    assert [row["scope"] for row in compare_all("c", "H2", h2, h2)] == ["ESS-19 2023 (verdict)", "France 2023"]


def survey(cost_2014, waiting_2023):
    """France and Germany, 20 respondents per country and wave, each its own psu: in 2014, ``cost_2014``
    of them have an Unmet healthcare need because of cost; in 2023, ``waiting_2023`` because of waiting."""
    rows = []
    for cntry, weight in (("FR", 1.0), ("DE", 3.0)):
        for wave, cases, barrier in ((2014, cost_2014, "cost"), (2023, waiting_2023, "waiting")):
            for i in range(20):
                unmet = float(i < cases)
                rows.append({"cntry": cntry, "wave": wave, "unmet_healthcare_need": unmet,
                             "cost_barrier": unmet if barrier == "cost" else 0.0,
                             "waiting_barrier": unmet if barrier == "waiting" else 0.0,
                             "pspwght": 1.0, "anweight": weight, "psu": f"{cntry}{wave}{i}", "stratum": "s",
                             "design_info_missing": False})
    return pd.DataFrame(rows)


def test_h1_is_rerun_for_france_and_the_ess19():
    # The Cost barrier goes from 50 % [28, 72] to 0 %, the Waiting barrier from 0 % to 50 %: CIs apart.
    verdicts = h1_verdicts(survey(cost_2014=10, waiting_2023=10))
    assert list(verdicts) == ["FR", "ESS-19"]
    assert {area: verdict.verdict for area, verdict in verdicts.items()} == {"FR": "confirmed", "ESS-19": "confirmed"}
    # One case each way: CIs overlap, nothing moves beyond them.
    assert h1_verdicts(survey(cost_2014=1, waiting_2023=1))["FR"].verdict == "refuted"


def test_the_benchmark_table_sets_france_against_both_benchmarks_on_prevalence_and_composition():
    table = benchmark_table(survey(cost_2014=10, waiting_2023=10))
    assert set(table["area"]) == {"FR", "Comparison group", "ESS-19 without France, pooled"}
    assert set(table["measure"]) == {"Prevalence", "Composition"}
    assert set(table["indicator"]) == {"cost_barrier", "waiting_barrier"}
    pooled = table[(table["area"] == "ESS-19 without France, pooled") & (table["measure"] == "Prevalence")
                   & (table["indicator"] == "cost_barrier") & (table["wave"] == 2014)]
    assert pooled["estimate"].iloc[0] == pytest.approx(50.0)
