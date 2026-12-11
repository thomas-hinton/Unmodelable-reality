"""Tests for the figures module.

Figures are checked by eye when the report is rendered. What is tested here is
the content of Figure 1, the operationalisation of Access to healthcare: every
ESS item it shows must be one the preparation module actually uses.
"""

from ess_access.figures import OPERATIONALISATION
from ess_access.prepare import BARRIER_ITEMS, COVARIATES, REASON_ITEMS


def dimension(name):
    return next(d for d in OPERATIONALISATION if d.name == name)


def test_every_item_shown_is_used_by_the_preparation_module():
    used = {"medtrun", "cntry", *REASON_ITEMS, *COVARIATES}
    shown = {item for d in OPERATIONALISATION for item in d.items}
    assert shown <= used


def test_barriers_show_the_items_of_the_barrier_rule():
    # Issue #14: Cost <- medtrnp, Waiting <- medtrwl + medtrnaa, Geographic <- medtrnl,
    # Supply = Waiting OR Geographic.
    assert set(dimension("Cost barrier").items) == {"medtrnp"}
    assert set(dimension("Waiting barrier").items) == {"medtrwl", "medtrnaa"}
    assert set(dimension("Geographic barrier").items) == {"medtrnl"}
    assert set(dimension("Supply barrier").items) == {"medtrwl", "medtrnaa", "medtrnl"}
    for barrier in ("Cost barrier", "Waiting barrier", "Geographic barrier", "Supply barrier"):
        key = barrier.lower().replace(" ", "_")
        assert set(dimension(barrier).items) == set(BARRIER_ITEMS[key])


def test_only_the_reasons_are_behind_the_filter():
    filtered = {d.name for d in OPERATIONALISATION if d.filtered}
    assert filtered == {"Cost barrier", "Waiting barrier", "Geographic barrier", "Supply barrier",
                        "Patient-side barriers"}


def test_social_stratification_uses_main_activity_of_all_respondents():
    # mainact is a filtered question (facts note, decision 1): mnactic is used instead.
    items = dimension("Social stratification").items
    assert "mnactic" in items
    assert "mainact" not in items
