"""Weighted logistic regressions of the Barriers on social position, Healthcare need held constant.

Spec #2 and issue #10: weighted logistic regressions on the whole population
(not only people with an Unmet healthcare need), with standard errors clustered
by psu. samplics has no logistic regression, so statsmodels' cluster-robust
(sandwich) standard errors are the practical equivalent of Taylor linearisation;
the strata are left out, which makes the standard errors slightly conservative
(ESS weighting guide, p. 5). The vocabulary follows `GLOSSARY.md`.

The regressions themselves are checked by running the notebook on the real
data; the tests cover what goes into them.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import SpecificationWarning

from ess_access.estimate import ESS19, Z_95, weight_for
from ess_access.prepare import code_labels

# Healthcare need (GLOSSARY.md): self-rated health and limitation in daily
# activities, as categories whose first level is the reference.
SELF_RATED_HEALTH = {1: "very good", 2: "good", 3: "fair", 4: "bad", 5: "very bad"}
HAMPERED = {3: "no", 2: "to some extent", 1: "a lot"}
HEALTHCARE_NEED = {"self-rated health": ("health", SELF_RATED_HEALTH),
                   "hampered in daily activities": ("hlthhmp", HAMPERED)}

# Social position and controls, as prepared: the first category is the reference
# (Q1, low education, under 30, male, urban). Income "not declared" is kept as a
# category of its own, because income non-response is socially patterned.
SOCIAL_POSITION = ("income_quintile", "education", "age_group", "gender", "area")
INCOME = "income_quintile"
# H3 (issue #11): rural vs urban, controlling for income quintile and age group
# (and Healthcare need and country, as in every model); urban is the reference.
H3_PREDICTORS = ("area", "income_quintile", "age_group")
COUNTRY, COUNTRY_BY_WAVE = "country", "country × wave"


@dataclass(frozen=True)
class ModelSpec:
    """One logistic regression: its outcome, area (a country or the ESS-19) and waves.

    With two waves, the model is the pooled one: income interacts with the
    later wave, and country × wave fixed effects absorb the wave itself.
    ``healthcare_need`` false leaves the Healthcare need controls out, for the
    Lazarsfeld elaboration; the sample stays the same. ``predictors`` are the
    social-position variables of the model: all of them by default (H2), fewer
    for H3 (``H3_PREDICTORS``). ``label`` names a robustness variant (issue #13)
    at the end of the model's name.
    """

    outcome: str
    area: str
    waves: tuple[int, ...] = (2023,)
    healthcare_need: bool = True
    predictors: tuple[str, ...] = SOCIAL_POSITION
    label: str = ""

    @property
    def pooled_waves(self) -> bool:
        return len(self.waves) > 1

    @property
    def weight(self) -> str:
        """``anweight`` for the ESS-19 pool, ``pspwght`` within one country (spec #2)."""
        return weight_for(self.area)

    @property
    def wave_label(self) -> str:
        return " + ".join(map(str, self.waves))

    @property
    def name(self) -> str:
        controls = "with Healthcare need" if self.healthcare_need else "without Healthcare need"
        name = f"{self.outcome}, {self.area}, {self.wave_label}, {controls}"
        if self.predictors == H3_PREDICTORS:
            name += ", H3 controls"
        return f"{name}, {self.label}" if self.label else name


def model_frame(dataset: pd.DataFrame, spec: ModelSpec) -> pd.DataFrame:
    """The respondents of ``spec``, complete on the outcome and every control.

    Healthcare need is always required, even in a model that leaves it out, so
    that models with and without it compare the same respondents. The country-
    waves without income data (Estonia ESS7) are left out (decision 3 of the
    facts note). ``cluster`` is the psu, made unique to its country and wave;
    no country-wave lacks it in ESS7 or ESS11, so a missing psu is an error, not
    a fallback.
    """
    frame = dataset[dataset["wave"].isin(spec.waves) & ~dataset["income_not_available"]]
    if spec.area != ESS19:
        frame = frame[frame["cntry"] == spec.area]
    frame = frame.assign(**{name: code_labels(frame[column], labels)
                            for name, (column, labels) in HEALTHCARE_NEED.items()})
    frame = frame.dropna(subset=[spec.outcome, *spec.predictors, *HEALTHCARE_NEED, spec.weight])
    if frame["psu"].isna().any():
        raise ValueError(f"{spec.name}: some respondents have no psu, so the standard errors "
                         "cannot be clustered")
    return frame.assign(cluster=frame["cntry"] + ":" + frame["wave"].astype(str) + ":"
                        + frame["psu"].astype(str))


def _dummies(values: pd.Series, name: str) -> pd.DataFrame:
    """One 0/1 column per level present but the first (the reference), named "<name>: <level>"."""
    if isinstance(values.dtype, pd.CategoricalDtype):
        levels = [level for level in values.cat.categories if (values == level).any()]
    else:
        levels = sorted(values.unique())
    return pd.DataFrame({f"{name}: {level}": (values == level).astype(float) for level in levels[1:]},
                        index=values.index)


def design_matrix(frame: pd.DataFrame, spec: ModelSpec) -> pd.DataFrame:
    """The predictors of ``spec`` for the respondents of ``frame``, without the intercept."""
    parts = [_dummies(frame[variable], variable) for variable in spec.predictors]
    if spec.healthcare_need:
        parts += [_dummies(frame[name], name) for name in HEALTHCARE_NEED]
    if spec.pooled_waves:
        later = (frame["wave"] == max(spec.waves)).astype(float)
        income = _dummies(frame[INCOME], INCOME)
        parts.append(income.mul(later, axis=0).add_suffix(f" × {max(spec.waves)}"))
        parts.append(_dummies(frame["cntry"] + " " + frame["wave"].astype(str), COUNTRY_BY_WAVE))
    elif spec.area == ESS19:
        parts.append(_dummies(frame["cntry"], COUNTRY))
    return pd.concat(parts, axis=1)


@dataclass
class LogitModel:
    """A fitted weighted logistic regression, with its sample."""

    spec: ModelSpec
    frame: pd.DataFrame = field(repr=False)
    design: pd.DataFrame = field(repr=False)
    result: sm.GLM = field(repr=False)

    @property
    def n(self) -> int:
        return len(self.frame)

    @property
    def n_cases(self) -> int:
        return int((self.frame[self.spec.outcome] == 1).sum())

    @property
    def clusters(self) -> int:
        return int(self.frame["cluster"].nunique())

    def estimable(self) -> pd.Series:
        """Whether each term's odds ratio can be estimated, by term (intercept first).

        A term whose respondents are all cases, or all non-cases, is separated: its
        odds ratio runs off to 0 or infinity. Likely with a rare outcome in one
        country (the Cost barrier in France).
        """
        outcome = self.frame[self.spec.outcome].to_numpy() == 1
        separated = [bool(outcome[column == 1].all() or not outcome[column == 1].any())
                     for column in self.design.to_numpy().T]
        return pd.Series([True, *(not flag for flag in separated)], index=self.result.params.index)

    def odds_ratios(self) -> pd.DataFrame:
        """One row per term: odds ratio, 95 % CI and p-value, with the model and its sample.

        Separated terms (see ``estimable``) are flagged and get no odds ratio, CI
        or p-value.
        """
        estimable = self.estimable().to_numpy()
        params = np.where(estimable, self.result.params.to_numpy(), np.nan)
        se = np.where(estimable, self.result.bse.to_numpy(), np.nan)
        return pd.DataFrame({
            "model": self.spec.name, "outcome": self.spec.outcome, "area": self.spec.area,
            "waves": self.spec.wave_label, "healthcare_need": self.spec.healthcare_need,
            "term": self.result.params.index.str.replace("const", "intercept"),
            "odds_ratio": np.exp(params),
            "ci_low": np.exp(params - Z_95 * se),
            "ci_high": np.exp(params + Z_95 * se),
            "p_value": np.where(estimable, self.result.pvalues.to_numpy(), np.nan),
            "estimable": estimable,
            "n": self.n, "n_cases": self.n_cases, "clusters": self.clusters,
            "weight": self.spec.weight, "converged": bool(self.result.converged),
        }).reset_index(drop=True)

    def interaction_test(self) -> dict:
        """Joint Wald test that every estimable wave × income term is zero (pooled models).

        A small p-value says the income gradient changed between the waves.
        """
        if not self.spec.pooled_waves:
            raise ValueError("only the pooled model has a wave × income interaction")
        names = self.result.params.index
        terms = [i for i, (name, estimable) in enumerate(zip(names, self.estimable()))
                 if estimable and name.startswith(f"{INCOME}: ") and " × " in name]
        restrictions = np.zeros((len(terms), len(names)))
        restrictions[range(len(terms)), terms] = 1.0
        test = self.result.wald_test(restrictions, scalar=True)
        return {"model": self.spec.name, "chi2": float(test.statistic), "df": len(terms),
                "p_value": float(test.pvalue)}

    def average_predictions(self, variable: str = INCOME) -> pd.DataFrame:
        """Weighted mean predicted probability (%) if everyone were in each level of ``variable``.

        The other predictors keep their observed values; the 95 % CI comes from
        the delta method with the clustered covariance. Single-wave models only.
        """
        if self.spec.pooled_waves:
            raise ValueError("average predictions are computed for single-wave models only")
        columns = [c for c in self.design.columns if c.startswith(f"{variable}: ")]
        levels = [level for level in self.frame[variable].cat.categories
                  if (self.frame[variable] == level).any()]
        weight = self.frame[self.spec.weight].to_numpy(float)
        covariance = self.result.cov_params().to_numpy()
        rows = []
        for level in levels:
            design = self.design.copy()
            design[columns] = 0.0
            if f"{variable}: {level}" in design:
                design[f"{variable}: {level}"] = 1.0
            x = sm.add_constant(design, has_constant="add").to_numpy()
            p = 1 / (1 + np.exp(-x @ self.result.params.to_numpy()))
            mean = np.average(p, weights=weight)
            gradient = np.average(x * (p * (1 - p))[:, None], axis=0, weights=weight)
            se = float(np.sqrt(gradient @ covariance @ gradient))
            rows.append({"model": self.spec.name, "outcome": self.spec.outcome, "variable": variable,
                         "level": level,
                         "estimate": 100 * mean, "ci_low": 100 * (mean - Z_95 * se),
                         "ci_high": 100 * (mean + Z_95 * se),
                         "n": int((self.frame[variable] == level).sum())})
        return pd.DataFrame(rows)


def fit(dataset: pd.DataFrame, spec: ModelSpec) -> LogitModel:
    """Fit ``spec`` on ``dataset``: weighted logit, standard errors clustered by psu."""
    frame = model_frame(dataset, spec)
    design = design_matrix(frame, spec)
    groups = pd.factorize(frame["cluster"])[0]
    with warnings.catch_warnings():
        # statsmodels warns that cluster-robust covariance is "not fully supported"
        # with var_weights. For a binomial GLM it gives the survey sandwich
        # (Σ_clusters of the weighted scores, with the usual small-sample
        # correction): checked by hand on the ESS11 data when this module was written.
        warnings.simplefilter("ignore", SpecificationWarning)
        result = sm.GLM(frame[spec.outcome].astype(float), sm.add_constant(design, has_constant="add"),
                        family=sm.families.Binomial(), var_weights=frame[spec.weight].astype(float)).fit(
            cov_type="cluster", cov_kwds={"groups": groups})
    return LogitModel(spec, frame, design, result)


def odds_ratio_table(models: list[LogitModel]) -> pd.DataFrame:
    """The odds ratios of every model, stacked: the full output, for the annexes."""
    return pd.concat([model.odds_ratios() for model in models], ignore_index=True)


# The social-position terms reported in Part 3: income and education.
KEY_VARIABLES = (INCOME, "education")


def key_odds_ratios(odds_ratios: pd.DataFrame, variables: tuple[str, ...] = KEY_VARIABLES) -> pd.DataFrame:
    """The rows of ``odds_ratios`` for the terms of ``variables`` (income and education by default)."""
    return odds_ratios[odds_ratios["term"].str.startswith(tuple(f"{variable}: " for variable in variables))]
