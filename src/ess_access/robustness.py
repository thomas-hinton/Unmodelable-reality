"""Robustness checks: do the H1 to H4 verdicts hold when the arbitrary choices change?

Lazarsfeld's "interchangeability of indices" (issue #13): each check reruns the
relevant hypotheses on a changed dataset, or with a changed index, and the
robustness table says whether each verdict stays the same. The checks:

1. the Waiting barrier as ``medtrwl`` alone, then ``medtrnaa`` alone (H1, H2);
2. the feeling about household income (``hincfel``) instead of the income
   quintiles (H2);
3. the Supply barrier instead of the Waiting barrier (H1, H2, H4);
4. the data-collection mode (facts note, decision 4): (a) without the video
   interviews, every country kept; (b) without the countries where video
   interviews are a sizeable share, NO, FI and SE (H1, H4);
5. a population-weighted pool of the 18 countries other than France instead of
   the equal-weight Comparison group (the benchmark of France).

The vocabulary follows `GLOSSARY.md`.
"""

from __future__ import annotations

import pandas as pd

from ess_access.estimate import (AFTER, BEFORE, COMPARISON_GROUP, COMPOSITION, ESS19, FRANCE, POOLED_WITHOUT_FRANCE,
                                 PREVALENCE, TOP_VS_BOTTOM_INCOME, H1Verdict, H2Verdict, H4Verdict, composition,
                                 country_composition, h1_verdict, h2_verdict, h4_verdict, pooled_without_france,
                                 prevalence)
from ess_access.models import INCOME, SOCIAL_POSITION, ModelSpec, fit
from ess_access.prepare import INDICATORS

# Facts note, section 3 and decision 4: the countries where 10 % or more of the
# ESS11 interviews were by video. France (4 %) is not among them.
HIGH_VIDEO_SHARE = ("NO", "FI", "SE")


def waiting_barrier_as(dataset: pd.DataFrame, column: str) -> pd.DataFrame:
    """A copy of ``dataset`` whose Waiting barrier is ``column`` (an item of it, or the Supply barrier)."""
    return dataset.assign(waiting_barrier=dataset[column])


def without_video_interviews(dataset: pd.DataFrame) -> pd.DataFrame:
    """A copy of ``dataset`` where the ESS11 video interviews leave every base; every country is kept.

    Their rows stay, with every indicator missing, so that estimates treat the
    face-to-face respondents as a domain: dropping the rows would leave strata
    with a single psu (Finland 2023), which Taylor linearisation cannot handle.
    """
    video = dataset["video_interview"] == 1
    indicators = [column for column in INDICATORS if column in dataset]
    return dataset.assign(**{column: dataset[column].where(~video) for column in indicators})


def without_countries(dataset: pd.DataFrame, countries: tuple[str, ...]) -> pd.DataFrame:
    """The respondents of every country but ``countries``, in both waves."""
    return dataset[~dataset["cntry"].isin(countries)]


Verdict = H1Verdict | H2Verdict | H4Verdict

# What each hypothesis is rerun on, the verdict first: H1 for France and the ESS-19;
# H2 on the 2023 ESS-19 model (the verdict) and France (reported); H4 in 2023 (the
# verdict) and 2014 (reported).
H1_BARRIERS = ("cost_barrier", "waiting_barrier")
H1_AREAS = (FRANCE, ESS19)
H2_AREAS = (ESS19, FRANCE)
H4_WAVES = (AFTER, BEFORE)

# Check 2: the feeling about household income in place of the income quintiles,
# its top category against the bottom one ("very difficult", the reference).
FEELING_PREDICTORS = tuple("subjective_income" if p == INCOME else p for p in SOCIAL_POSITION)
TOP_VS_BOTTOM_FEELING = "subjective_income: living comfortably"


def h1_verdicts(dataset: pd.DataFrame) -> dict[str, H1Verdict]:
    """H1 rerun on ``dataset``: the verdict of France and of the ESS-19, from the Prevalence."""
    table = prevalence(dataset, H1_BARRIERS)
    return {area: h1_verdict(table, area) for area in H1_AREAS}


def h2_verdicts(dataset: pd.DataFrame, predictors: tuple[str, ...] = SOCIAL_POSITION,
                term: str = TOP_VS_BOTTOM_INCOME, label: str = "") -> dict[str, H2Verdict]:
    """H2 rerun on ``dataset``: the 2023 Waiting barrier models of the ESS-19 and France.

    ``predictors`` and ``term`` change the income measure (check 2); ``label``
    names the variant in the model names.
    """
    verdicts = {}
    for area in H2_AREAS:
        model = fit(dataset, ModelSpec("waiting_barrier", area, predictors=predictors, label=label))
        verdicts[area] = h2_verdict(model.odds_ratios(), model.spec.name, term)
    return verdicts


def h4_verdicts(dataset: pd.DataFrame) -> dict[int, H4Verdict]:
    """H4 rerun on ``dataset``: the verdict of 2023 and of 2014, from the country Compositions."""
    table = country_composition(dataset)
    return {wave: h4_verdict(table, wave) for wave in H4_WAVES}


def _scope(hypothesis: str, key: str | int) -> str:
    """The scope of one verdict, "(verdict)" marking the one that gives the hypothesis its verdict."""
    if hypothesis == "H4":
        return f"{key} (verdict)" if key == AFTER else str(key)
    label = "France" if key == FRANCE else str(key)
    if hypothesis == "H2":
        return f"{label} {AFTER} (verdict)" if key == ESS19 else f"{label} {AFTER}"
    return label


def key_figures(verdict: Verdict) -> str:
    """The figures a verdict rests on, in one line for the robustness table."""
    if isinstance(verdict, H1Verdict):
        # H1 rests on non-overlapping CIs, so they are part of the figures.
        cells = verdict.figures.set_index(["indicator", "wave"])

        def cell(indicator: str, wave: int) -> str:
            figure = cells.loc[(indicator, wave)]
            return f"{figure['estimate']:.1f} [{figure['ci_low']:.1f}, {figure['ci_high']:.1f}]"

        return ", ".join(f"{label} {cell(indicator, BEFORE)} -> {cell(indicator, AFTER)} %"
                         for label, indicator in (("Cost barrier", "cost_barrier"),
                                                  ("Waiting barrier", "waiting_barrier")))
    if isinstance(verdict, H2Verdict):
        return (f"OR {verdict.term} {verdict.odds_ratio:.2f} [{verdict.ci_low:.2f}, {verdict.ci_high:.2f}], "
                f"n = {verdict.n:,}")
    return f"Spearman r = {verdict.spearman_r:.2f} across {verdict.n_countries} countries (p = {verdict.p_value:.2f})"


ROBUSTNESS_COLUMNS = ("check", "hypothesis", "scope", "baseline_verdict", "check_verdict", "same_verdict",
                      "baseline_figures", "check_figures")


def compare(check: str, hypothesis: str, scope: str, baseline: Verdict, variant: Verdict) -> dict:
    """One row of the robustness table: the verdict of the main analysis against the verdict of ``check``."""
    if type(baseline) is not type(variant):
        raise TypeError(f"cannot compare a {type(baseline).__name__} with a {type(variant).__name__}")
    return {"check": check, "hypothesis": hypothesis, "scope": scope, "baseline_verdict": baseline.verdict,
            "check_verdict": variant.verdict, "same_verdict": baseline.verdict == variant.verdict,
            "baseline_figures": key_figures(baseline), "check_figures": key_figures(variant)}


def compare_all(check: str, hypothesis: str, baseline: dict, variant: dict) -> list[dict]:
    """The rows of ``check`` for one hypothesis: each verdict of ``baseline`` against the same one of ``variant``."""
    return [compare(check, hypothesis, _scope(hypothesis, key), baseline[key], variant[key]) for key in baseline]


def benchmark_table(dataset: pd.DataFrame) -> pd.DataFrame:
    """Check 5: France, the Comparison group and the population-weighted benchmark.

    The Prevalence and the Composition of the Cost and Waiting barriers, each
    wave, with their 95 % CIs: the countries other than France counting
    equally, or in proportion to their population.
    """
    tables = [table for measure, estimate in ((PREVALENCE, prevalence), (COMPOSITION, composition))
              for table in (estimate(dataset, H1_BARRIERS), pooled_without_france(dataset, measure, H1_BARRIERS))]
    table = pd.concat(tables, ignore_index=True)
    return table[table["area"].isin([FRANCE, COMPARISON_GROUP, POOLED_WITHOUT_FRANCE])].reset_index(drop=True)


def benchmark_rows(check: str, benchmark: pd.DataFrame) -> list[dict]:
    """Check 5: the H1 criterion applied to each benchmark, on the Prevalence and on the Composition."""
    rows = []
    for measure in (PREVALENCE, COMPOSITION):
        table = benchmark[benchmark["measure"] == measure.name]
        rows.append(compare(check, f"H1 criterion on the benchmark ({measure.name})", "benchmark of France",
                            h1_verdict(table, COMPARISON_GROUP), h1_verdict(table, POOLED_WITHOUT_FRANCE)))
    return rows


def robustness_table(rows: list[dict]) -> pd.DataFrame:
    """The robustness table for the annexes: one row per check and hypothesis (see ``compare``)."""
    return pd.DataFrame(rows, columns=list(ROBUSTNESS_COLUMNS))
