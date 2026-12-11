"""Tests for the robustness checks (issue #13), run on small synthetic analysis datasets.

The checks rerun the hypotheses on a changed dataset; these tests check the
changes themselves and the robustness table that compares the verdicts.
"""

import pandas as pd
import pytest

from ess_access.estimate import H2Verdict, h1_verdict, h4_verdict
from ess_access.robustness import (HIGH_VIDEO_SHARE, compare, robustness_table, waiting_barrier_as,
                                   without_countries, without_video_interviews)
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
