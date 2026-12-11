"""Estimation: from the analysis dataset to tidy tables of Prevalence and Composition, and the verdicts.

Every estimate is weighted and comes with its 95 % confidence interval and its
unweighted n. The rules are those of spec #2 and issue #8; the vocabulary
follows `GLOSSARY.md`.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

with warnings.catch_warnings():
    # samplics warns on import that it is archived; it is still the pinned library.
    warnings.simplefilter("ignore", FutureWarning)
    from samplics import PopParam, TaylorEstimator

from ess_access.prepare import BARRIER_ITEMS, ESS19_TOTAL, SINGLE_ITEMS
from ess_access.verify_raw_data import ESS_19

# The Barriers and the single reason items (kept for the robustness checks).
REASONS = (*BARRIER_ITEMS, *SINGLE_ITEMS)

PREVALENCE_UNIT = "% of the population"
COMPOSITION_UNIT = "% of people with an Unmet healthcare need"


@dataclass(frozen=True)
class Measure:
    """What a table measures: its name, its unit, its indicators and its base."""

    name: str
    unit: str
    indicators: tuple[str, ...]
    among_unmet: bool  # base: people with an Unmet healthcare need only, or everyone


PREVALENCE = Measure("Prevalence", PREVALENCE_UNIT, ("unmet_healthcare_need", *REASONS), among_unmet=False)
COMPOSITION = Measure("Composition", COMPOSITION_UNIT, REASONS, among_unmet=True)

# Weights (spec #2): pspwght within one country, anweight for pooled estimates.
COUNTRY_WEIGHT, POOLED_WEIGHT = "pspwght", "anweight"



TABLE_COLUMNS = ("measure", "unit", "indicator", "area", "wave", "estimate", "se", "ci_low", "ci_high",
                 "n", "n_cases", "weight", "variance_method", "design_fallback")

# Areas of the tables, besides the country codes.
FRANCE = "FR"
COMPARISON_GROUP = "Comparison group"
ESS19 = ESS19_TOTAL  # the ESS-19 pool, labelled as in the count table


def weight_for(area: str) -> str:
    """The weight of an estimate for ``area``: ``anweight`` for the ESS-19 pool, ``pspwght`` for a country."""
    return POOLED_WEIGHT if area == ESS19 else COUNTRY_WEIGHT

TAYLOR = "Taylor linearisation (psu, stratum)"
# Fallbacks where design information is missing for a country (spec #2): standard
# errors clustered by country for pooled estimates; a country on its own cannot be
# clustered by country, so its respondents are treated as a simple random sample.
CLUSTERED_BY_COUNTRY = "standard errors clustered by country"
SIMPLE_RANDOM_SAMPLE = "simple random sample (no design information)"
MEAN_OF_COUNTRIES = "mean of the country estimates, independent samples"
Z_95 = 1.959963984540054


def _share(y: pd.Series, in_base: pd.Series, weight: pd.Series, psu: pd.Series,
           stratum: pd.Series) -> tuple[float, float, float, float]:
    """Weighted share of 1s in ``y`` among the base, its standard error and 95 % CI, in %.

    The base is estimated as a domain of the whole sample, so that every psu
    stays in the variance calculation.

    samplics divides by each domain's estimate (for the coefficient of
    variation), so a share of exactly 0 fails. Rows outside the base therefore
    get y = 1, which does not change the estimate in the base, and a share of 0
    in the base is estimated through its complement, which has the same variance.
    """
    in_base = in_base.to_numpy(bool)
    y = y.to_numpy(float)
    complement = np.nansum(y[in_base]) == 0
    if complement:
        y = 1 - y
    estimator = TaylorEstimator(PopParam.mean, alpha=0.05)
    estimator.estimate(y=np.where(in_base, y, 1.0), samp_weight=weight.to_numpy(float),
                       psu=psu.to_numpy(), stratum=stratum.to_numpy(), domain=in_base)
    share, se, low, high = (float(estimator.point_est[True]), float(estimator.stderror[True]),
                            float(estimator.lower_ci[True]), float(estimator.upper_ci[True]))
    if complement:
        share, low, high = 1 - share, 1 - high, 1 - low
    return 100 * share, 100 * se, 100 * low, 100 * high


def _estimate(frame: pd.DataFrame, indicator: str, weight: str, among_unmet: bool,
              domain: pd.Series | None = None) -> dict:
    """Estimate of ``indicator`` among everyone, or only among people with an Unmet healthcare need.

    ``domain`` restricts the base further (a social group, say); it is still
    estimated as a domain of the whole ``frame``.
    """
    in_base = frame[indicator].notna()
    if domain is not None:
        in_base &= domain
    if among_unmet:
        in_base &= frame["unmet_healthcare_need"] == 1
    if not frame["design_info_missing"].any():
        # psu and stratum codes are made unique to their country, for pooled estimates.
        method = TAYLOR
        psu = frame["cntry"] + ":" + frame["psu"].astype(str)
        stratum = frame["cntry"] + ":" + frame["stratum"].astype(str)
    elif frame["cntry"].nunique() > 1:
        method = CLUSTERED_BY_COUNTRY
        psu, stratum = frame["cntry"], pd.Series("all", index=frame.index)
    else:
        method = SIMPLE_RANDOM_SAMPLE
        psu, stratum = pd.Series(np.arange(len(frame)), index=frame.index), pd.Series("all", index=frame.index)
    estimate, se, low, high = _share(frame[indicator], in_base, frame[weight], psu, stratum)
    return {"estimate": estimate, "se": se, "ci_low": low, "ci_high": high, "n": int(in_base.sum()),
            "n_cases": int((in_base & (frame[indicator] == 1)).sum()), "weight": weight,
            "variance_method": method, "design_fallback": method != TAYLOR}


def _comparison_group(countries: pd.DataFrame) -> dict:
    """The Comparison group: the unweighted mean of the country estimates other than France.

    Each country counts equally. The countries are independent samples, so the
    variance of the mean is the sum of their variances over the number of countries squared.
    """
    others = countries[countries["area"] != FRANCE]
    estimate = others["estimate"].mean()
    se = float(np.sqrt((others["se"] ** 2).sum())) / len(others)
    return {"estimate": estimate, "se": se, "ci_low": estimate - Z_95 * se,
            "ci_high": estimate + Z_95 * se, "n": int(others["n"].sum()),
            "n_cases": int(others["n_cases"].sum()), "weight": COUNTRY_WEIGHT,
            "variance_method": MEAN_OF_COUNTRIES, "design_fallback": bool(others["design_fallback"].any())}


def _table(dataset: pd.DataFrame, measure: Measure, indicators: tuple[str, ...] | None = None) -> pd.DataFrame:
    rows = []
    for wave, in_wave in dataset.groupby("wave"):
        for indicator in indicators or measure.indicators:
            label = {"measure": measure.name, "unit": measure.unit, "indicator": indicator, "wave": wave}
            countries = pd.DataFrame(
                [{**label, "area": cntry, **_estimate(frame, indicator, COUNTRY_WEIGHT, measure.among_unmet)}
                 for cntry, frame in in_wave.groupby("cntry")])
            rows += countries.to_dict("records")
            if (countries["area"] != FRANCE).any():
                rows.append({**label, "area": COMPARISON_GROUP, **_comparison_group(countries)})
            rows.append({**label, "area": ESS19,
                         **_estimate(in_wave, indicator, POOLED_WEIGHT, measure.among_unmet)})
    return pd.DataFrame(rows, columns=list(TABLE_COLUMNS))


def prevalence(dataset: pd.DataFrame, indicators: tuple[str, ...] | None = None) -> pd.DataFrame:
    """Weighted Prevalence (primary measure) of the Unmet healthcare need, each Barrier and single item.

    The base is everyone whose indicator is known. One row per indicator, area
    (each country, the Comparison group, the ESS-19) and wave. ``indicators``
    limits the table to some of them (the robustness checks need only two).
    """
    return _table(dataset, PREVALENCE, indicators)


def composition(dataset: pd.DataFrame, indicators: tuple[str, ...] | None = None) -> pd.DataFrame:
    """Weighted Composition (secondary measure) of the Barriers and single reason items.

    The base is the respondents with an Unmet healthcare need whose reasons are
    known. A respondent can cite several Barriers, so the shares do not sum to
    100 %. One row per Barrier or item, area and wave. ``indicators`` limits
    the table to some of them.
    """
    return _table(dataset, COMPOSITION, indicators)


# Robustness check 5 (issue #13): the benchmark of France as one population-weighted
# pool of the other countries, instead of the equal-weight Comparison group.
POOLED_WITHOUT_FRANCE = "ESS-19 without France, pooled"


def pooled_without_france(dataset: pd.DataFrame, measure: Measure = PREVALENCE,
                          indicators: tuple[str, ...] | None = None) -> pd.DataFrame:
    """``measure`` of ``indicators`` for the countries other than France pooled with ``anweight``.

    Each country counts in proportion to its population, not equally as in the
    Comparison group. One row per indicator and wave, in the columns of
    ``prevalence``, with Taylor 95 % CIs.
    """
    others = dataset[dataset["cntry"] != FRANCE]
    rows = [{"measure": measure.name, "unit": measure.unit, "indicator": indicator, "area": POOLED_WITHOUT_FRANCE,
             "wave": wave, **_estimate(in_wave, indicator, POOLED_WEIGHT, measure.among_unmet)}
            for wave, in_wave in others.groupby("wave") for indicator in indicators or measure.indicators]
    return pd.DataFrame(rows, columns=list(TABLE_COLUMNS))


# The social gradient of the Barriers described in Figure 3 (spec #2, user story 40).
GRADIENT_BARRIERS = ("cost_barrier", "waiting_barrier")
GROUP_COLUMNS = ("group", "level", "indicator", "area", "wave", "estimate", "se", "ci_low", "ci_high",
                 "n", "n_cases", "weight", "variance_method", "design_fallback")


def prevalence_by_group(dataset: pd.DataFrame, group: str, area: str = "FR", wave: int = 2023,
                        indicators: tuple[str, ...] = GRADIENT_BARRIERS) -> pd.DataFrame:
    """Weighted Prevalence of ``indicators`` in each level of ``group`` (e.g. "income_quintile").

    For one country (``pspwght``) or the ESS-19 pool (``anweight``) in one wave.
    Each level is a domain of the whole country-wave sample, so its 95 % CI
    keeps every psu. One row per level that has respondents, in category order,
    and indicator; income "not declared" is a level like the others.
    """
    in_wave = dataset[dataset["wave"] == wave]
    frame = in_wave if area == ESS19 else in_wave[in_wave["cntry"] == area]
    weight = weight_for(area)
    values = frame[group]
    levels = values.cat.categories if isinstance(values.dtype, pd.CategoricalDtype) else sorted(values.dropna().unique())
    rows = [{"group": group, "level": level, "indicator": indicator, "area": area, "wave": wave,
             **_estimate(frame, indicator, weight, among_unmet=False, domain=values == level)}
            for level in levels if (values == level).any() for indicator in indicators]
    return pd.DataFrame(rows, columns=list(GROUP_COLUMNS))


# The two waves compared, and the pre-registered H1 criterion (spec #2, user story 37).
BEFORE, AFTER = 2014, 2023


@dataclass(frozen=True)
class H1Verdict:
    """The H1 verdict for one area, with the Prevalence figures behind it.

    H1 is "confirmed" if the Cost barrier Prevalence falls and the Waiting
    barrier Prevalence rises between 2014 and 2023, each with non-overlapping
    95 % CIs; "nuanced" if only one of the two movements is observed;
    "refuted" otherwise.
    """

    area: str
    verdict: str
    cost_fell: bool
    waiting_rose: bool
    figures: pd.DataFrame

    def __str__(self) -> str:
        lines = [f"H1, {self.area}: {self.verdict}",
                 f"  Cost barrier falls (CIs apart): {'yes' if self.cost_fell else 'no'}",
                 f"  Waiting barrier rises (CIs apart): {'yes' if self.waiting_rose else 'no'}"]
        for figure in self.figures.itertuples():
            lines.append(f"  {figure.indicator} {figure.wave}: {figure.estimate:.1f} % "
                         f"[{figure.ci_low:.1f}, {figure.ci_high:.1f}] ({PREVALENCE_UNIT}, n = {figure.n:,})")
        return "\n".join(lines)

    def to_frame(self) -> pd.DataFrame:
        """The verdict and its figures, one row per Barrier and wave, for export."""
        frame = self.figures.assign(area=self.area, verdict=self.verdict, cost_fell=self.cost_fell,
                                    waiting_rose=self.waiting_rose)
        return frame[["area", "verdict", "cost_fell", "waiting_rose", "indicator", "wave",
                      "estimate", "ci_low", "ci_high", "n"]]


def h1_verdict(prevalence_table: pd.DataFrame, area: str) -> H1Verdict:
    """Apply the pre-registered H1 criterion to the Prevalence of ``area`` (e.g. "FR", "ESS-19")."""
    figures = prevalence_table[
        (prevalence_table["area"] == area)
        & prevalence_table["indicator"].isin(["cost_barrier", "waiting_barrier"])
        & prevalence_table["wave"].isin([BEFORE, AFTER])
    ].sort_values(["indicator", "wave"]).reset_index(drop=True)
    cell = figures.set_index(["indicator", "wave"])
    if len(cell) != 4:
        raise ValueError(f"the Prevalence table lacks the Cost or Waiting barrier of {area} in 2014 or 2023")

    cost_fell = cell.loc[("cost_barrier", AFTER), "ci_high"] < cell.loc[("cost_barrier", BEFORE), "ci_low"]
    waiting_rose = cell.loc[("waiting_barrier", AFTER), "ci_low"] > cell.loc[("waiting_barrier", BEFORE), "ci_high"]
    verdict = ("confirmed" if cost_fell and waiting_rose
               else "nuanced" if cost_fell or waiting_rose
               else "refuted")
    return H1Verdict(area, verdict, bool(cost_fell), bool(waiting_rose), figures)


# The pre-registered H2 criterion (spec #2, user story 38): the odds ratio of the
# top vs the bottom income quintile, Q1 being the reference of every model.
TOP_VS_BOTTOM_INCOME = "income_quintile: Q5"


@dataclass(frozen=True)
class H2Verdict:
    """The H2 verdict for one model, with the odds ratio behind it.

    H2 is "confirmed" if the odds ratio of the top vs the bottom income quintile
    is below 1 with a 95 % CI excluding 1; "refuted" if the CI includes 1 (a flat
    gradient). An odds ratio above 1 with a CI excluding 1 (the better-off more
    affected) is an "inverse gradient": a separate, notable finding, neither
    confirmed nor refuted.
    """

    model: str
    verdict: str
    odds_ratio: float
    ci_low: float
    ci_high: float
    n: int
    term: str = TOP_VS_BOTTOM_INCOME

    def __str__(self) -> str:
        label = ("top vs bottom income quintile (Q5 vs Q1)" if self.term == TOP_VS_BOTTOM_INCOME
                 else f"{self.term} vs the bottom category")
        return (f"H2, {self.model}: {self.verdict}\n"
                f"  Odds ratio, {label}: "
                f"{self.odds_ratio:.2f} [{self.ci_low:.2f}, {self.ci_high:.2f}] (95 % CI, n = {self.n:,})")

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([{"model": self.model, "verdict": self.verdict, "term": self.term,
                              "odds_ratio": self.odds_ratio, "ci_low": self.ci_low,
                              "ci_high": self.ci_high, "n": self.n}])


def _term(odds_ratios: pd.DataFrame, model: str, term: str) -> pd.Series:
    """The row of ``term`` in ``model`` of an odds-ratio table."""
    found = odds_ratios[(odds_ratios["model"] == model) & (odds_ratios["term"] == term)]
    if len(found) != 1:
        raise ValueError(f"the odds-ratio table lacks {term} for the model {model!r}")
    return found.iloc[0]


def h2_verdict(odds_ratios: pd.DataFrame, model: str, term: str = TOP_VS_BOTTOM_INCOME) -> H2Verdict:
    """Apply the pre-registered H2 criterion to ``model`` in an odds-ratio table.

    ``term`` is the top vs bottom income term: Q5 vs Q1 by default; the income
    robustness check uses the top level of the feeling about household income.
    """
    q5 = _term(odds_ratios, model, term)
    verdict = ("confirmed" if q5["ci_high"] < 1
               else "inverse gradient" if q5["ci_low"] > 1
               else "refuted")
    return H2Verdict(model, verdict, float(q5["odds_ratio"]), float(q5["ci_low"]), float(q5["ci_high"]),
                     int(q5["n"]), term)


# The pre-registered H3 criterion (spec #2, user story 41): the odds ratio of
# rural vs urban respondents, urban being the reference of every model.
RURAL_VS_URBAN = "area: rural"
H3_BARRIERS = ("geographic_barrier", "waiting_barrier")


def _rural_direction(odds_ratio: float, ci_low: float, ci_high: float) -> str:
    """Whether a Barrier is higher or lower among rural respondents, and whether the CI excludes 1.

    A separated term (see ``models.LogitModel.estimable``) has no odds ratio: "not estimable".
    """
    if np.isnan(odds_ratio):
        return "not estimable"
    side = "higher" if odds_ratio > 1 else "lower"
    significant = ci_low > 1 or ci_high < 1
    return f"{side} among rural respondents, {'significant' if significant else 'not significant'}"


@dataclass(frozen=True)
class H3Verdict:
    """The H3 verdict for one area and wave, with the rural vs urban odds ratios behind it.

    H3 is "confirmed" if the Geographic or the Waiting barrier is more frequent
    among rural respondents with Healthcare need held constant: a rural vs urban
    odds ratio above 1 with a 95 % CI excluding 1. Otherwise "refuted", with the
    direction of each odds ratio reported.
    """

    area: str
    wave: str
    verdict: str
    figures: pd.DataFrame  # one row per Barrier: model, outcome, odds ratio, CI, n, direction

    def __str__(self) -> str:
        lines = [f"H3, {self.area} {self.wave}: {self.verdict}"]
        for figure in self.figures.itertuples():
            lines.append(f"  {figure.model}: odds ratio, rural vs urban, {figure.odds_ratio:.2f} "
                         f"[{figure.ci_low:.2f}, {figure.ci_high:.2f}] (95 % CI, n = {figure.n:,}): "
                         f"{figure.direction}")
        return "\n".join(lines)

    def to_frame(self) -> pd.DataFrame:
        """The verdict and its odds ratios, one row per Barrier, for export."""
        return self.figures.assign(area=self.area, wave=self.wave, verdict=self.verdict, term=RURAL_VS_URBAN)[
            ["area", "wave", "model", "outcome", "verdict", "term", "odds_ratio", "ci_low", "ci_high", "n", "direction"]]


def h3_verdict(odds_ratios: pd.DataFrame, geographic_model: str, waiting_model: str) -> H3Verdict:
    """Apply the pre-registered H3 criterion to the Geographic and Waiting barrier models of one area and wave."""
    rural_terms = [_term(odds_ratios, model, RURAL_VS_URBAN) for model in (geographic_model, waiting_model)]
    rows = []
    for model, rural in zip((geographic_model, waiting_model), rural_terms):
        rows.append({"model": model, "outcome": rural["outcome"], "odds_ratio": float(rural["odds_ratio"]),
                     "ci_low": float(rural["ci_low"]), "ci_high": float(rural["ci_high"]),
                     "n": int(rural["n"]),
                     "direction": _rural_direction(rural["odds_ratio"], rural["ci_low"], rural["ci_high"])})
    figures = pd.DataFrame(rows)
    verdict = "confirmed" if (figures["ci_low"] > 1).any() else "refuted"
    return H3Verdict(str(rural_terms[0]["area"]), str(rural_terms[0]["waves"]), verdict, figures)


# H4 (spec #2): the country as a collective with a contextual property (Lazarsfeld).
H4_BARRIERS = GRADIENT_BARRIERS  # the Cost and Waiting barriers


def country_composition(dataset: pd.DataFrame) -> pd.DataFrame:
    """Weighted Composition of the Cost and Waiting barriers in each country and wave, with ``pspwght``.

    The base is the respondents with an Unmet healthcare need whose reasons are
    known; ``n`` (often small) is their unweighted number. One row per
    country, wave and indicator, in the columns of ``composition``; no
    Comparison group or ESS-19 row.
    """
    rows = [{"measure": COMPOSITION.name, "unit": COMPOSITION.unit, "indicator": indicator, "area": cntry,
             "wave": wave, **_estimate(frame, indicator, COUNTRY_WEIGHT, among_unmet=True)}
            for (wave, cntry), frame in dataset.groupby(["wave", "cntry"]) for indicator in H4_BARRIERS]
    return pd.DataFrame(rows, columns=list(TABLE_COLUMNS))


@dataclass(frozen=True)
class H4Verdict:
    """The H4 verdict for one wave, with the country Compositions behind it.

    H4 is "confirmed" if the Spearman correlation across the ESS-19 countries
    between the Cost barrier Composition and the Waiting barrier Composition is
    negative (where cost holds few people back, waiting holds many back);
    "refuted" if it is positive or zero. With 19 countries it reads as a
    tendency, not a strict significance test; the p-value is reported only.
    A country whose Composition is missing is left out (see ``n_countries``).
    """

    wave: int
    verdict: str
    spearman_r: float
    p_value: float
    figures: pd.DataFrame  # one row per country: area, cost_barrier, waiting_barrier, n

    @property
    def n_countries(self) -> int:
        return len(self.figures)

    def __str__(self) -> str:
        lines = [f"H4, {self.wave}: {self.verdict}",
                 f"  Spearman r = {self.spearman_r:.2f} across {self.n_countries} countries "
                 f"(p = {self.p_value:.2f}, a tendency, not a strict test)",
                 f"  Composition, {COMPOSITION_UNIT}; n = unweighted people with an Unmet healthcare need:"]
        for figure in self.figures.itertuples():
            lines.append(f"  {figure.area}: Cost barrier {figure.cost_barrier:.1f} %, "
                         f"Waiting barrier {figure.waiting_barrier:.1f} % (n = {figure.n:,})")
        return "\n".join(lines)

    def to_frame(self) -> pd.DataFrame:
        """The verdict and the country Compositions behind it, one row per country, for export."""
        return self.figures.assign(wave=self.wave, verdict=self.verdict, spearman_r=self.spearman_r,
                                   p_value=self.p_value, n_countries=self.n_countries)[
            ["wave", "verdict", "spearman_r", "p_value", "n_countries", "area", "cost_barrier",
             "waiting_barrier", "n"]]


def h4_verdict(country_table: pd.DataFrame, wave: int) -> H4Verdict:
    """Apply the pre-registered H4 criterion to the country Compositions of ``wave``.

    ``country_table`` is ``country_composition`` (or ``composition``: its
    pooled rows, Comparison group and ESS-19, are left out).
    """
    rows = country_table[(country_table["wave"] == wave) & country_table["area"].isin(ESS_19)
                         & country_table["indicator"].isin(H4_BARRIERS)]
    figures = rows.pivot(index="area", columns="indicator", values="estimate")[list(H4_BARRIERS)]
    figures["n"] = rows[rows["indicator"] == H4_BARRIERS[0]].set_index("area")["n"].astype(int)
    figures = figures.dropna().reset_index()
    figures.columns.name = None
    if len(figures) < 3:
        raise ValueError(f"H4 needs the Cost and Waiting barrier Composition of at least 3 countries in {wave}")
    r, p_value = spearmanr(figures["cost_barrier"], figures["waiting_barrier"])
    if np.isnan(r):
        raise ValueError(f"Spearman r is undefined in {wave}: a Composition is the same in every country")
    verdict = "confirmed" if r < 0 else "refuted"
    return H4Verdict(wave, verdict, float(r), float(p_value), figures)
