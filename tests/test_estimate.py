"""Tests for the estimation module, run on small synthetic analysis datasets.

Each test builds an analysis dataset by hand, with the columns the preparation
module produces, and checks the tables or verdicts that come out against
answers worked out by hand.
"""

import pandas as pd
import pytest

from ess_access.estimate import (COMPOSITION, composition, country_composition, h1_verdict, h2_verdict,
                                 h3_verdict, h4_verdict, pooled_without_france, prevalence, prevalence_by_group)
from ess_access.verify_raw_data import ESS_19

BARRIERS = ["cost_barrier", "waiting_barrier", "geographic_barrier", "supply_barrier"]
SINGLE_ITEMS = ["time_off_work", "other_commitments", "waiting_list", "no_appointment", "other_reason"]


def person(cntry="FR", wave=2014, unmet=0, barriers=(), weight=1.0, psu=None, stratum=1):
    """One respondent of the analysis dataset.

    ``unmet`` is the Unmet healthcare need (1, 0 or None for missing);
    ``barriers`` lists the Barriers and single items marked. ``weight`` is used
    as both ``pspwght`` and ``anweight``. The psu defaults to the respondent
    itself (an unclustered design).
    """
    def flag(column):
        if unmet is None:
            return None
        return float(column in barriers) if unmet == 1 else 0.0

    return {
        "cntry": cntry, "wave": wave,
        "unmet_healthcare_need": None if unmet is None else float(unmet),
        **{column: flag(column) for column in (*BARRIERS, *SINGLE_ITEMS)},
        "pspwght": weight, "anweight": weight,
        "psu": None if psu is None else f"{cntry}-{wave}-psu{psu}",
        "stratum": f"{cntry}-{wave}-stratum{stratum}",
        "design_info_missing": False,
    }


def dataset(rows):
    """The analysis dataset made of ``rows``; a respondent without a psu is its own psu."""
    frame = pd.DataFrame(rows)
    frame["idno"] = range(len(frame))
    own_psu = "own-" + frame["idno"].astype(str)
    frame["psu"] = frame["psu"].where(frame["psu"].notna(), own_psu)
    return frame


def row(table, indicator, area="FR", wave=2014):
    found = table[(table["indicator"] == indicator) & (table["area"] == area) & (table["wave"] == wave)]
    assert len(found) == 1, f"expected one row for {indicator}, {area}, {wave}"
    return found.iloc[0]


def test_a_doubled_weight_counts_double():
    # One respondent with an Unmet healthcare need weighing 2, two without weighing 1:
    # the weighted Prevalence is 2 / (2 + 1 + 1) = 50 %, the unweighted share 33 %.
    table = prevalence(dataset([
        person(unmet=1, barriers=["cost_barrier"], weight=2.0),
        person(unmet=0, weight=1.0),
        person(unmet=0, weight=1.0),
    ]))
    estimate = row(table, "unmet_healthcare_need")
    assert estimate["estimate"] == pytest.approx(50.0)
    assert estimate["n"] == 3
    assert estimate["unit"] == "% of the population"


def clustered_sample(clustered):
    """Ten psus of ten respondents; the Unmet healthcare need is shared within a psu.

    With ``clustered`` false, each respondent is its own psu: the same data
    treated as a simple random sample.
    """
    return [person(unmet=int(cluster < 3), barriers=["cost_barrier"], psu=cluster if clustered else None)
            for cluster in range(10) for _ in range(10)]


def test_a_clustered_sample_gives_a_wider_ci_than_a_simple_random_sample():
    clustered = row(prevalence(dataset(clustered_sample(clustered=True))), "unmet_healthcare_need")
    simple = row(prevalence(dataset(clustered_sample(clustered=False))), "unmet_healthcare_need")
    assert clustered["estimate"] == pytest.approx(30.0)
    assert simple["estimate"] == pytest.approx(30.0)
    assert simple["ci_low"] < 30.0 < simple["ci_high"]
    assert clustered["ci_high"] - clustered["ci_low"] > 2 * (simple["ci_high"] - simple["ci_low"])


def test_composition_uses_only_people_with_an_unmet_healthcare_need_and_prevalence_everyone():
    # Four respondents with an Unmet healthcare need, one citing cost; six without one;
    # one whose Unmet healthcare need is missing (left out of both bases).
    data = dataset([
        person(unmet=1, barriers=["cost_barrier"]),
        *[person(unmet=1, barriers=["waiting_barrier"]) for _ in range(3)],
        *[person(unmet=0) for _ in range(6)],
        person(unmet=None),
    ])
    in_population = row(prevalence(data), "cost_barrier")
    among_unmet = row(composition(data), "cost_barrier")
    assert in_population["estimate"] == pytest.approx(10.0)
    assert in_population["n"] == 10
    assert in_population["n_cases"] == 1
    assert among_unmet["estimate"] == pytest.approx(25.0)
    assert among_unmet["n"] == 4
    assert among_unmet["n_cases"] == 1
    assert among_unmet["measure"] == "Composition"
    assert among_unmet["unit"] == "% of people with an Unmet healthcare need"


def test_prevalence_and_composition_can_be_limited_to_some_indicators():
    data = dataset([person(unmet=1, barriers=["cost_barrier"]), person(unmet=0)])
    for table in (prevalence(data, indicators=("cost_barrier", "waiting_barrier")),
                  composition(data, indicators=("cost_barrier", "waiting_barrier"))):
        assert set(table["indicator"]) == {"cost_barrier", "waiting_barrier"}
    assert row(prevalence(data, indicators=("cost_barrier",)), "cost_barrier")["estimate"] == pytest.approx(50.0)


def nineteen_countries():
    """France: 2 respondents, both with an Unmet healthcare need (100 %).
    Germany: 20 respondents, 10 with one (50 %). The 17 others: 4 respondents, 1 with one (25 %).
    """
    rows = [person("FR", unmet=1, barriers=["cost_barrier"]) for _ in range(2)]
    rows += [person("DE", unmet=int(i < 10), barriers=["cost_barrier"]) for i in range(20)]
    for cntry in sorted(set(ESS_19) - {"FR", "DE"}):
        rows += [person(cntry, unmet=int(i == 0), barriers=["cost_barrier"]) for i in range(4)]
    return dataset(rows)


def test_the_comparison_group_is_the_equal_weight_mean_of_18_country_estimates_without_france():
    benchmark = row(prevalence(nineteen_countries()), "unmet_healthcare_need", area="Comparison group")
    # (17 × 25 % + 50 %) / 18; the population-weighted pool of the 18 would give 27 / 88 = 30.7 %,
    # and France included would pull it up.
    assert benchmark["estimate"] == pytest.approx((17 * 25 + 50) / 18)
    assert benchmark["n"] == 17 * 4 + 20
    assert benchmark["ci_low"] < benchmark["estimate"] < benchmark["ci_high"]


def test_the_population_weighted_benchmark_pools_the_18_countries_without_france_with_anweight():
    # Robustness check 5: the 88 respondents of the 18 countries, 27 with an Unmet healthcare
    # need (10 in Germany, 17 elsewhere): 27 / 88, against 26.4 % for the equal-weight Comparison group.
    table = pooled_without_france(nineteen_countries(), indicators=("unmet_healthcare_need",))
    pool = row(table, "unmet_healthcare_need", area="ESS-19 without France, pooled")
    assert pool["estimate"] == pytest.approx(100 * 27 / 88)
    assert (pool["n"], pool["n_cases"], pool["weight"]) == (88, 27, "anweight")
    assert pool["ci_low"] < pool["estimate"] < pool["ci_high"]
    assert len(table) == 1


def test_the_population_weighted_benchmark_can_measure_composition():
    # Among the 27 with an Unmet healthcare need, all cite the Cost barrier.
    table = pooled_without_france(nineteen_countries(), COMPOSITION, indicators=("cost_barrier",))
    pool = row(table, "cost_barrier", area="ESS-19 without France, pooled")
    assert pool["estimate"] == pytest.approx(100.0)
    assert pool["n"] == 27
    assert pool["measure"] == "Composition"


def test_the_ess19_pools_all_19_countries_with_anweight():
    data = nineteen_countries()
    data.loc[data["cntry"] == "DE", "anweight"] = 3.0
    pool = row(prevalence(data), "unmet_healthcare_need", area="ESS-19")
    # France 2 of 2, Germany 10 of 20 weighing 3 each, the 17 others 1 of 4:
    # (2 + 30 + 17) / (2 + 60 + 68).
    assert pool["estimate"] == pytest.approx(100 * 49 / 130)
    assert pool["n"] == 2 + 20 + 68
    assert pool["weight"] == "anweight"


def test_the_clustered_by_country_fallback_is_applied_and_flagged_when_design_variables_are_missing():
    data = nineteen_countries()
    germany = data["cntry"] == "DE"
    data.loc[germany, ["psu", "stratum"]] = None
    data.loc[germany, "design_info_missing"] = True
    table = prevalence(data)

    pool = row(table, "unmet_healthcare_need", area="ESS-19")
    assert pool["variance_method"] == "standard errors clustered by country"
    assert pool["design_fallback"]
    assert pool["ci_low"] < pool["estimate"] < pool["ci_high"]
    # Germany alone cannot be clustered by country: its respondents are treated as a
    # simple random sample, and flagged.
    assert row(table, "unmet_healthcare_need", area="DE")["design_fallback"]
    assert row(table, "unmet_healthcare_need", area="Comparison group")["design_fallback"]
    # Countries with their design variables keep Taylor linearisation.
    austria = row(table, "unmet_healthcare_need", area="AT")
    assert not austria["design_fallback"]
    assert austria["variance_method"] == "Taylor linearisation (psu, stratum)"


def test_without_missing_design_variables_no_estimate_is_flagged():
    assert not prevalence(nineteen_countries())["design_fallback"].any()


def prevalence_of(cost_2014, cost_2023, waiting_2014, waiting_2023, area="FR"):
    """A Prevalence table holding only the Cost and Waiting barriers; each is (estimate, ci_low, ci_high)."""
    cells = {("cost_barrier", 2014): cost_2014, ("cost_barrier", 2023): cost_2023,
             ("waiting_barrier", 2014): waiting_2014, ("waiting_barrier", 2023): waiting_2023}
    return pd.DataFrame([{"measure": "Prevalence", "indicator": indicator, "area": area, "wave": wave,
                          "estimate": estimate, "ci_low": low, "ci_high": high, "n": 1000}
                         for (indicator, wave), (estimate, low, high) in cells.items()])


@pytest.mark.parametrize("cost_2023, waiting_2023, verdict", [
    # Cost falls and Waiting rises, CIs apart: both movements.
    ((5, 4, 6), (8, 7, 9), "confirmed"),
    # Cost falls with CIs apart, Waiting rises but its CIs overlap: one movement.
    ((5, 4, 6), (4.5, 3.5, 5.5), "nuanced"),
    # Waiting rises with CIs apart, Cost does not move: one movement.
    ((10, 9, 11), (8, 7, 9), "nuanced"),
    # Both move the right way but every CI overlaps: no movement.
    ((9, 8, 10), (4.5, 3.5, 5.5), "refuted"),
    # Cost rises and Waiting falls, CIs apart: the opposite movements.
    ((15, 14, 16), (1, 0.5, 1.5), "refuted"),
])
def test_h1_verdict_follows_the_pre_registered_criterion(cost_2023, waiting_2023, verdict):
    table = prevalence_of(cost_2014=(10, 9, 11), cost_2023=cost_2023,
                          waiting_2014=(3, 2, 4), waiting_2023=waiting_2023)
    assert h1_verdict(table, "FR").verdict == verdict


def test_h1_verdict_carries_the_figures_behind_it():
    table = prevalence_of((10, 9, 11), (5, 4, 6), (3, 2, 4), (8, 7, 9), area="ESS-19")
    result = h1_verdict(table, "ESS-19")
    assert result.area == "ESS-19"
    assert result.cost_fell and result.waiting_rose
    assert "10.0 % [9.0, 11.0]" in str(result)
    assert "8.0 % [7.0, 9.0]" in str(result)


def odds_ratios_of(odds_ratio, ci_low, ci_high, model="waiting_barrier, ESS-19, 2023"):
    """An odds-ratio table holding the income terms of one model, Q5 set to the given figures."""
    terms = {"income_quintile: Q2": (0.9, 0.8, 1.0), "income_quintile: Q5": (odds_ratio, ci_low, ci_high)}
    return pd.DataFrame([{"model": model, "area": "ESS-19", "outcome": "waiting_barrier", "term": term,
                          "odds_ratio": estimate, "ci_low": low, "ci_high": high, "n": 30000}
                         for term, (estimate, low, high) in terms.items()])


@pytest.mark.parametrize("q5, verdict", [
    # The top quintile is less often held back by waiting, CI below 1: the gradient persists.
    ((0.70, 0.60, 0.82), "confirmed"),
    # Below 1 but the CI includes 1: flat.
    ((0.90, 0.78, 1.04), "refuted"),
    # Above 1 but the CI includes 1: flat too.
    ((1.10, 0.95, 1.27), "refuted"),
    # The better-off are more affected, CI above 1: a separate, notable finding.
    ((1.30, 1.12, 1.51), "inverse gradient"),
])
def test_h2_verdict_follows_the_pre_registered_criterion(q5, verdict):
    assert h2_verdict(odds_ratios_of(*q5), "waiting_barrier, ESS-19, 2023").verdict == verdict


def test_h2_verdict_carries_the_odds_ratio_behind_it():
    result = h2_verdict(odds_ratios_of(0.7, 0.6, 0.82), "waiting_barrier, ESS-19, 2023")
    assert result.odds_ratio == pytest.approx(0.7)
    assert (result.ci_low, result.ci_high) == pytest.approx((0.6, 0.82))
    assert "0.70 [0.60, 0.82]" in str(result)


def test_h2_verdict_can_rest_on_another_top_vs_bottom_term():
    # The income robustness check: feeling about income, "living comfortably" vs "very difficult".
    table = pd.DataFrame([{"model": "m", "term": "subjective_income: living comfortably", "odds_ratio": 0.6,
                           "ci_low": 0.5, "ci_high": 0.72, "n": 30000}])
    result = h2_verdict(table, "m", term="subjective_income: living comfortably")
    assert result.verdict == "confirmed"
    assert "subjective_income: living comfortably" in str(result)
    assert result.to_frame()["term"].iloc[0] == "subjective_income: living comfortably"


GEOGRAPHIC_MODEL = "geographic_barrier, ESS-19, 2023, H3 controls"
WAITING_MODEL = "waiting_barrier, ESS-19, 2023, H3 controls"


def rural_odds_ratios(geographic, waiting):
    """An odds-ratio table holding the rural vs urban term of the two H3 models, set to the given figures."""
    rows = []
    for model, outcome, (estimate, low, high) in ((GEOGRAPHIC_MODEL, "geographic_barrier", geographic),
                                                   (WAITING_MODEL, "waiting_barrier", waiting)):
        rows += [{"model": model, "area": "ESS-19", "waves": "2023", "outcome": outcome, "term": term,
                  "odds_ratio": value[0], "ci_low": value[1], "ci_high": value[2], "n": 30000}
                 for term, value in (("income_quintile: Q5", (0.9, 0.7, 1.1)),
                                     ("area: rural", (estimate, low, high)))]
    return pd.DataFrame(rows)


@pytest.mark.parametrize("geographic, waiting, verdict", [
    # The Geographic barrier is more frequent among rural respondents, CI above 1.
    ((1.60, 1.30, 1.97), (1.05, 0.90, 1.22), "confirmed"),
    # The Waiting barrier is more frequent among rural respondents, CI above 1.
    ((1.20, 0.95, 1.52), (1.25, 1.08, 1.45), "confirmed"),
    # Neither CI excludes 1.
    ((1.20, 0.95, 1.52), (1.05, 0.90, 1.22), "refuted"),
    # Significantly lower among rural respondents: refuted too, the direction is reported.
    ((0.70, 0.55, 0.89), (0.80, 0.69, 0.93), "refuted"),
])
def test_h3_verdict_follows_the_pre_registered_criterion(geographic, waiting, verdict):
    result = h3_verdict(rural_odds_ratios(geographic, waiting), GEOGRAPHIC_MODEL, WAITING_MODEL)
    assert result.verdict == verdict


def test_h3_verdict_carries_the_odds_ratios_and_the_direction_behind_it():
    result = h3_verdict(rural_odds_ratios((0.70, 0.55, 0.89), (1.10, 0.95, 1.27)),
                        GEOGRAPHIC_MODEL, WAITING_MODEL)
    figures = result.figures.set_index("outcome")
    assert figures.loc["geographic_barrier", "odds_ratio"] == pytest.approx(0.70)
    assert figures.loc["geographic_barrier", "direction"] == "lower among rural respondents, significant"
    assert figures.loc["waiting_barrier", "direction"] == "higher among rural respondents, not significant"
    assert (result.area, result.wave) == ("ESS-19", "2023")
    assert str(result).startswith("H3, ESS-19 2023: refuted")
    assert "0.70 [0.55, 0.89]" in str(result) and "1.10 [0.95, 1.27]" in str(result)
    assert set(result.to_frame()["verdict"]) == {"refuted"}


def test_a_rural_term_without_an_odds_ratio_is_reported_as_not_estimable():
    nan = float("nan")
    result = h3_verdict(rural_odds_ratios((nan, nan, nan), (1.05, 0.90, 1.22)), GEOGRAPHIC_MODEL, WAITING_MODEL)
    assert result.verdict == "refuted"
    assert result.figures.set_index("outcome").loc["geographic_barrier", "direction"] == "not estimable"


def test_h3_verdict_refuses_a_table_without_the_rural_term():
    table = rural_odds_ratios((1.6, 1.3, 1.97), (1.0, 0.9, 1.1))
    with pytest.raises(ValueError, match="area: rural"):
        h3_verdict(table[table["term"] != "area: rural"], GEOGRAPHIC_MODEL, WAITING_MODEL)


def test_prevalence_by_group_is_weighted_within_each_income_quintile_of_france_2023():
    rows = [
        # Q1: one of two respondents has the Waiting barrier, but weighs 3: 3 / (3 + 1) = 75 %.
        {**person("FR", 2023, unmet=1, barriers=["waiting_barrier"], weight=3.0), "income_quintile": "Q1"},
        {**person("FR", 2023, unmet=0), "income_quintile": "Q1"},
        # Not declared: kept as its own group, one of four (25 %).
        {**person("FR", 2023, unmet=1, barriers=["cost_barrier"]), "income_quintile": "not declared"},
        *[{**person("FR", 2023, unmet=0), "income_quintile": "not declared"} for _ in range(3)],
        # Another wave and another country: left out.
        {**person("FR", 2014, unmet=1, barriers=["waiting_barrier"]), "income_quintile": "Q1"},
        {**person("DE", 2023, unmet=1, barriers=["waiting_barrier"]), "income_quintile": "Q1"},
    ]
    data = dataset(rows)
    data["income_quintile"] = pd.Categorical(data["income_quintile"],
                                             ["Q1", "Q2", "Q3", "Q4", "Q5", "not declared", "not available"])
    table = prevalence_by_group(data, "income_quintile", area="FR", wave=2023)

    def cell(indicator, level):
        found = table[(table["indicator"] == indicator) & (table["level"] == level)]
        assert len(found) == 1
        return found.iloc[0]

    assert cell("waiting_barrier", "Q1")["estimate"] == pytest.approx(75.0)
    assert cell("waiting_barrier", "Q1")["n"] == 2
    assert cell("cost_barrier", "not declared")["estimate"] == pytest.approx(25.0)
    assert cell("waiting_barrier", "not declared")["estimate"] == pytest.approx(0.0)
    assert cell("cost_barrier", "not declared")["n"] == 4
    # Only the groups with respondents, in their category order.
    assert list(table["level"].unique()) == ["Q1", "not declared"]
    assert set(table["group"]) == {"income_quintile"}
    assert set(table["weight"]) == {"pspwght"}


def test_country_composition_is_weighted_within_each_country_and_wave_among_people_with_an_unmet_healthcare_need():
    rows = [
        # FR 2014: of two people with an Unmet healthcare need, the one citing cost weighs 3: 3 / 4 = 75 %.
        person("FR", 2014, unmet=1, barriers=["cost_barrier"], weight=3.0),
        person("FR", 2014, unmet=1, barriers=["waiting_barrier"], weight=1.0),
        # People without an Unmet healthcare need are outside the base.
        *[person("FR", 2014, unmet=0) for _ in range(5)],
        # DE 2023: one of two cites waiting, unweighted 50 %.
        person("DE", 2023, unmet=1, barriers=["waiting_barrier"]),
        person("DE", 2023, unmet=1, barriers=["geographic_barrier"]),
        person("DE", 2023, unmet=0),
    ]
    table = country_composition(dataset(rows))
    assert row(table, "cost_barrier", "FR", 2014)["estimate"] == pytest.approx(75.0)
    assert row(table, "waiting_barrier", "FR", 2014)["estimate"] == pytest.approx(25.0)
    assert row(table, "cost_barrier", "FR", 2014)["n"] == 2
    assert row(table, "waiting_barrier", "DE", 2023)["estimate"] == pytest.approx(50.0)
    assert row(table, "waiting_barrier", "DE", 2023)["n"] == 2
    # Only countries, only the Cost and Waiting barriers, each weighted with pspwght.
    assert set(table["area"]) == {"FR", "DE"}
    assert set(table["indicator"]) == {"cost_barrier", "waiting_barrier"}
    assert set(table["weight"]) == {"pspwght"}
    assert set(table["unit"]) == {"% of people with an Unmet healthcare need"}


def country_compositions(cost, waiting, wave=2023):
    """A country-level Composition table: one country per pair of Cost and Waiting barrier shares."""
    countries = ESS_19[:len(cost)]
    rows = []
    for cntry, cost_share, waiting_share in zip(countries, cost, waiting):
        for indicator, share in (("cost_barrier", cost_share), ("waiting_barrier", waiting_share)):
            rows.append({"measure": "Composition", "indicator": indicator, "area": cntry, "wave": wave,
                         "estimate": share, "ci_low": share - 5, "ci_high": share + 5, "n": 40})
    return pd.DataFrame(rows)


@pytest.mark.parametrize("waiting, r, verdict", [
    # The lower the Cost barrier, the higher the Waiting barrier: a price / waiting trade-off.
    ((40, 30, 20, 10), -1.0, "confirmed"),
    # Both rise together: no trade-off.
    ((10, 20, 30, 40), 1.0, "refuted"),
    # Ranks (2, 4, 1, 3) against (1, 2, 3, 4): sum of squared rank gaps 10, r = 1 - 6 * 10 / (4 * 15) = 0.
    ((20, 40, 10, 30), 0.0, "refuted"),
])
def test_h4_verdict_follows_the_pre_registered_criterion(waiting, r, verdict):
    result = h4_verdict(country_compositions(cost=(5, 10, 15, 20), waiting=waiting), wave=2023)
    assert result.spearman_r == pytest.approx(r, abs=1e-12)
    assert result.verdict == verdict


def test_h4_verdict_uses_only_the_countries_of_its_wave_and_carries_the_figures_behind_it():
    table = pd.concat([
        country_compositions(cost=(5, 10, 15, 20), waiting=(40, 30, 20, 10), wave=2023),
        country_compositions(cost=(5, 10, 15, 20), waiting=(10, 20, 30, 40), wave=2014),
        # Pooled areas are not countries: left out even if present.
        country_compositions(cost=(99,), waiting=(99,), wave=2023).assign(area="ESS-19"),
    ])
    result = h4_verdict(table, wave=2023)
    assert (result.wave, result.verdict, result.n_countries) == (2023, "confirmed", 4)
    figures = result.figures.set_index("area")
    assert list(figures.columns[:2]) == ["cost_barrier", "waiting_barrier"]
    assert figures.loc["AT", "waiting_barrier"] == pytest.approx(40)
    assert figures.loc["AT", "n"] == 40
    text = str(result)
    assert text.startswith("H4, 2023: confirmed")
    assert "Spearman r = -1.00 across 4 countries" in text
    assert "AT: Cost barrier 5.0 %, Waiting barrier 40.0 % (n = 40)" in text
    assert set(result.to_frame()["verdict"]) == {"confirmed"}


@pytest.mark.filterwarnings("ignore::scipy.stats.ConstantInputWarning")
def test_h4_verdict_refuses_countries_that_all_share_one_composition():
    # A constant Composition has no ranks: Spearman r is undefined, not "refuted".
    with pytest.raises(ValueError, match="undefined"):
        h4_verdict(country_compositions(cost=(10, 10, 10, 10), waiting=(40, 30, 20, 10)), wave=2023)
