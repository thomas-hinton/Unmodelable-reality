"""Tests for the regression inputs, run on small synthetic analysis datasets.

The model fitting itself is checked by running the notebook on the real data
(spec #2); these tests check what goes into it: the sample, the reference
categories, the fixed effects, the wave × income interaction and the clusters.
"""

import pandas as pd
import pytest

from ess_access.models import H3_PREDICTORS, ModelSpec, design_matrix, fit, key_odds_ratios, model_frame
from ess_access.prepare import AGE_GROUPS, INCOME_QUINTILES, SUBJECTIVE_INCOME_LEVELS

CATEGORIES = {
    "income_quintile": INCOME_QUINTILES,
    "education": ("low", "medium", "high"),
    "age_group": AGE_GROUPS,
    "gender": ("male", "female"),
    "area": ("urban", "rural"),
}


def person(cntry="FR", wave=2023, waiting=0, income="Q1", education="low", weight=1.0, psu=None,
           health=2.0, hlthhmp=3.0, **overrides):
    """One respondent of the analysis dataset, with the columns the models use."""
    return {
        "cntry": cntry, "wave": wave, "waiting_barrier": waiting, "cost_barrier": 0.0,
        "unmet_healthcare_need": waiting,
        "income_quintile": income, "income_not_available": income == "not available",
        "education": education, "age_group": "30-44", "gender": "female", "area": "urban",
        "health": health, "hlthhmp": hlthhmp, "anweight": weight, "pspwght": weight,
        "psu": psu, "stratum": 1.0, **overrides,
    }


def dataset(rows):
    frame = pd.DataFrame(rows)
    for column, categories in CATEGORIES.items():
        frame[column] = pd.Categorical(frame[column], list(categories))
    # A respondent without a psu is its own psu.
    frame["psu"] = frame["psu"].where(frame["psu"].notna(), pd.Series(range(len(frame))) + 1000)
    return frame


def mixed_sample():
    """France and Germany, both waves, four income categories, two education levels, two health levels."""
    rows = []
    for cntry in ("FR", "DE"):
        for wave in (2014, 2023):
            for income in ("Q1", "Q2", "Q5", "not declared"):
                for education in ("low", "high"):
                    rows += [person(cntry, wave, waiting=float(i == 0), income=income, education=education,
                                    health=1.0 + (i == 1), hlthhmp=3.0 - (i == 2))
                             for i in range(3)]
    return rows


def test_the_2023_ess19_model_has_q1_as_income_reference_keeps_not_declared_and_has_country_fixed_effects():
    spec = ModelSpec("waiting_barrier", "ESS-19")
    columns = design_matrix(model_frame(dataset(mixed_sample()), spec), spec).columns
    assert "income_quintile: Q5" in columns
    assert "income_quintile: not declared" in columns
    # Q1 is the reference; "not available" and the unused Q3, Q4 get no column.
    assert not {"income_quintile: Q1", "income_quintile: not available", "income_quintile: Q3"} & set(columns)
    assert "education: high" in columns and "education: low" not in columns
    # Healthcare need: "very good" health and "not hampered" are the references.
    assert {"self-rated health: good", "hampered in daily activities: to some extent"} <= set(columns)
    assert not {"self-rated health: very good", "hampered in daily activities: no"} & set(columns)
    # One country is the reference of the country fixed effects.
    assert [c for c in columns if c.startswith("country")] == ["country: FR"]
    assert not any("×" in c for c in columns)


def test_a_model_of_france_alone_has_no_country_fixed_effect_and_uses_pspwght():
    spec = ModelSpec("waiting_barrier", "FR")
    frame = model_frame(dataset(mixed_sample()), spec)
    assert set(frame["cntry"]) == {"FR"} and set(frame["wave"]) == {2023}
    assert spec.weight == "pspwght"
    assert ModelSpec("waiting_barrier", "ESS-19").weight == "anweight"
    assert not any(c.startswith("country") for c in design_matrix(frame, spec).columns)


def test_the_pooled_model_interacts_income_with_the_wave_and_has_country_by_wave_fixed_effects():
    spec = ModelSpec("waiting_barrier", "ESS-19", waves=(2014, 2023))
    columns = design_matrix(model_frame(dataset(mixed_sample()), spec), spec).columns
    assert "income_quintile: Q5" in columns
    assert "income_quintile: Q5 × 2023" in columns
    assert "income_quintile: not declared × 2023" in columns
    # Country × wave fixed effects absorb the wave itself: three of the four country-waves.
    assert sorted(c for c in columns if c.startswith("country")) == [
        "country × wave: DE 2023", "country × wave: FR 2014", "country × wave: FR 2023"]


def test_the_pooled_model_leaves_out_the_country_waves_without_income_data():
    rows = mixed_sample() + [person("EE", 2014, income="not available") for _ in range(5)]
    rows += [person("EE", 2023, income="Q5") for _ in range(5)]
    frame = model_frame(dataset(rows), ModelSpec("waiting_barrier", "ESS-19", waves=(2014, 2023)))
    assert not ((frame["cntry"] == "EE") & (frame["wave"] == 2014)).any()
    assert ((frame["cntry"] == "EE") & (frame["wave"] == 2023)).sum() == 5


def test_models_with_and_without_healthcare_need_are_fitted_on_the_same_respondents():
    rows = mixed_sample() + [person(health=None), person(hlthhmp=None), person(waiting=None),
                             person(education=None)]
    data = dataset(rows)
    with_need = ModelSpec("waiting_barrier", "ESS-19")
    without_need = ModelSpec("waiting_barrier", "ESS-19", healthcare_need=False)
    assert len(model_frame(data, with_need)) == len(model_frame(data, without_need)) == 2 * 4 * 2 * 3
    assert any(c.startswith("self-rated health") for c in design_matrix(model_frame(data, with_need), with_need))
    assert not any(c.startswith(("self-rated health", "hampered"))
                   for c in design_matrix(model_frame(data, without_need), without_need))


def test_psus_are_clusters_within_their_country_and_wave():
    rows = [person("FR", 2023, psu=1), person("DE", 2023, psu=1), person("FR", 2014, psu=1)]
    frame = model_frame(dataset(rows), ModelSpec("waiting_barrier", "ESS-19", waves=(2014, 2023)))
    assert frame["cluster"].nunique() == 3


def test_the_fitted_odds_ratio_is_weighted():
    # Q1: 1 of 2 with the Waiting barrier, but it weighs 3: odds 3 / 1.
    # Q5: 1 of 5: odds 1 / 4. Odds ratio Q5 vs Q1 = (1 / 4) / 3.
    rows = [person(waiting=1.0, weight=3.0), person(waiting=0.0)]
    rows += [person(waiting=float(i == 0), income="Q5") for i in range(5)]
    spec = ModelSpec("waiting_barrier", "FR", healthcare_need=False)
    model = fit(dataset(rows), spec)
    q5 = model.odds_ratios().set_index("term").loc["income_quintile: Q5"]
    assert q5["odds_ratio"] == pytest.approx(1 / 12, rel=1e-6)
    assert q5["ci_low"] < q5["odds_ratio"] < q5["ci_high"]
    assert q5["n"] == 7 and q5["model"] == spec.name


def clustered_sample(clustered):
    """Twenty psus of five respondents per income quintile; the Waiting barrier is shared within a psu."""
    rows = []
    for income in ("Q1", "Q5"):
        for cluster in range(20):
            waiting = float(cluster < (8 if income == "Q1" else 5))
            rows += [person(waiting=waiting, income=income, psu=f"{income}{cluster}" if clustered else None)
                     for _ in range(5)]
    return dataset(rows)


def test_standard_errors_are_clustered_by_psu():
    spec = ModelSpec("waiting_barrier", "FR", healthcare_need=False)

    def ci_width(clustered):
        q5 = fit(clustered_sample(clustered), spec).odds_ratios().set_index("term").loc["income_quintile: Q5"]
        return q5["ci_high"] / q5["ci_low"]

    assert ci_width(clustered=True) > 1.5 * ci_width(clustered=False)


def test_a_level_without_any_case_gets_no_odds_ratio_and_is_flagged():
    # Nobody in Q5 has the Waiting barrier: its odds ratio runs off to 0 (separation).
    rows = [person(waiting=float(i < 2)) for i in range(5)]
    rows += [person(waiting=float(i == 0), income="Q2") for i in range(5)]
    rows += [person(waiting=0.0, income="Q5") for _ in range(5)]
    odds_ratios = fit(dataset(rows), ModelSpec("waiting_barrier", "FR", healthcare_need=False)).odds_ratios()
    terms = odds_ratios.set_index("term")
    assert not terms.loc["income_quintile: Q5", "estimable"]
    assert terms.loc["income_quintile: Q5", ["odds_ratio", "ci_low", "ci_high"]].isna().all()
    assert terms.loc["income_quintile: Q2", "estimable"]
    assert terms.loc["income_quintile: Q2", "odds_ratio"] > 0


def test_a_model_refuses_respondents_without_design_information():
    # Clustering needs every psu: a missing one would silently become a cluster "nan".
    data = dataset(mixed_sample())
    data["psu"] = data["psu"].astype(object)
    data.loc[data.index[data["wave"] == 2023][0], "psu"] = None
    with pytest.raises(ValueError, match="psu"):
        model_frame(data, ModelSpec("waiting_barrier", "ESS-19"))


def test_key_odds_ratios_keep_the_income_and_education_terms():
    rows = [person(waiting=float(i < 2), education=education, income=income, health=1.0 + (i == 1))
            for income in ("Q1", "Q5") for education in ("low", "high") for i in range(5)]
    key = key_odds_ratios(fit(dataset(rows), ModelSpec("waiting_barrier", "FR")).odds_ratios())
    assert list(key["term"]) == ["income_quintile: Q5", "education: high"]


def test_the_h3_model_controls_for_healthcare_need_income_age_and_country_only():
    rows = mixed_sample() + [person(area="rural", education=None, gender=None) for _ in range(3)]
    spec = ModelSpec("geographic_barrier", "ESS-19", predictors=H3_PREDICTORS)
    data = dataset([{**row, "geographic_barrier": row["waiting_barrier"]} for row in rows])
    frame = model_frame(data, spec)
    # Education and gender are not controls of H3: missing values there do not drop anyone.
    assert len(frame) == 2 * 4 * 2 * 3 + 3  # the 2023 respondents of mixed_sample, and the three added
    columns = design_matrix(frame, spec).columns
    assert "area: rural" in columns and "area: urban" not in columns
    assert {"income_quintile: Q5", "self-rated health: good", "country: FR"} <= set(columns)
    assert not any(c.startswith(("education", "gender")) for c in columns)
    assert spec.name != ModelSpec("geographic_barrier", "ESS-19").name


def test_a_robustness_model_on_the_feeling_about_income_has_very_difficult_as_reference_and_its_own_name():
    feelings = ("very difficult", "coping", "living comfortably", "not declared")
    rows = [{**row, "subjective_income": feelings[i % 4]} for i, row in enumerate(mixed_sample())]
    data = dataset(rows)
    data["subjective_income"] = pd.Categorical(data["subjective_income"], list(SUBJECTIVE_INCOME_LEVELS))
    predictors = ("subjective_income", "education", "age_group", "gender", "area")
    spec = ModelSpec("waiting_barrier", "ESS-19", predictors=predictors, label="income: feeling about income")
    columns = design_matrix(model_frame(data, spec), spec).columns
    assert {"subjective_income: living comfortably", "subjective_income: not declared"} <= set(columns)
    assert "subjective_income: very difficult" not in columns
    assert not any(c.startswith("income_quintile") for c in columns)
    assert spec.name == "waiting_barrier, ESS-19, 2023, with Healthcare need, income: feeling about income"
