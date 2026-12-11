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

from ess_access.estimate import AFTER, BEFORE, H1Verdict, H2Verdict, H4Verdict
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


def robustness_table(rows: list[dict]) -> pd.DataFrame:
    """The robustness table for the annexes: one row per check and hypothesis (see ``compare``)."""
    return pd.DataFrame(rows, columns=list(ROBUSTNESS_COLUMNS))
