"""Figures for the report, drawn from the estimation tables.

Every figure is readable in black and white (grey levels and hatches, never
colour alone). The title that states the finding is the caption, written in the
report; the source line is exported next to the figure by ``source_line`` so
that its N comes from the data. Figures are not tested automatically (spec #2):
they are checked by running the notebook and rendering the report.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from ess_access.estimate import AFTER, BEFORE, COMPARISON_GROUP, ESS19, FRANCE

# Display names, in the vocabulary of GLOSSARY.md.
LABELS = {
    "unmet_healthcare_need": "Unmet healthcare need",
    "cost_barrier": "Cost barrier",
    "waiting_barrier": "Waiting barrier",
    "geographic_barrier": "Geographic barrier",
    "supply_barrier": "Supply barrier",
    "time_off_work": "Could not take time off work",
    "other_commitments": "Other commitments",
    "waiting_list": "Waiting list too long",
    "no_appointment": "No appointment available",
    "other_reason": "Other reason",
}
AREA_LABELS = {
    ESS19: "ESS-19", COMPARISON_GROUP: "Comparison group",
    "AT": "Austria", "BE": "Belgium", "CH": "Switzerland", "DE": "Germany", "EE": "Estonia",
    "ES": "Spain", "FI": "Finland", "FR": "France", "GB": "United Kingdom", "HU": "Hungary",
    "IE": "Ireland", "IL": "Israel", "LT": "Lithuania", "NL": "Netherlands", "NO": "Norway",
    "PL": "Poland", "PT": "Portugal", "SE": "Sweden", "SI": "Slovenia",
}

# Figure 2 stacks every reason once: the Supply barrier (Waiting + Geographic) and
# the two halves of the Waiting barrier would count some reasons twice.
STACKED_REASONS = ("cost_barrier", "waiting_barrier", "geographic_barrier", "time_off_work",
                   "other_commitments", "other_reason")
STACK_STYLE = {  # (fill grey level, hatch)
    "cost_barrier": ("0.15", ""),
    "waiting_barrier": ("0.55", ""),
    "geographic_barrier": ("1.0", "///"),
    "time_off_work": ("1.0", "..."),
    "other_commitments": ("1.0", "xx"),
    "other_reason": ("0.85", ""),
}
WAVE_STYLE = {BEFORE: ("1.0", "///"), AFTER: ("0.3", "")}  # (fill grey level, hatch)

EDITIONS = "ESS7 ed. 2.3, ESS11 ed. 4.2"


def source_line(weighting: str, n: int, base: str) -> str:
    """The source line printed under a figure, in the report convention."""
    return f"Source: {EDITIONS}, weighted ({weighting}), N = {n:,} {base}."


def composition_source(composition: pd.DataFrame) -> str:
    """Source line of Figure 2: N = the bases of its four bars."""
    bars = composition[composition["area"].isin([FRANCE, COMPARISON_GROUP])
                       & (composition["indicator"] == "cost_barrier")]
    return source_line("pspwght within each country; Comparison group = unweighted mean of the "
                       "18 country estimates", int(bars["n"].sum()),
                       "respondents with an Unmet healthcare need and known reasons")


def prevalence_by_country_source(prevalence: pd.DataFrame,
                                 indicator: str = "unmet_healthcare_need") -> str:
    """Source line of Figure 5: N = the ESS-19 bases of both waves."""
    pool = prevalence[(prevalence["area"] == ESS19) & (prevalence["indicator"] == indicator)]
    return source_line("pspwght within each country; anweight for the ESS-19", int(pool["n"].sum()),
                       "respondents in the ESS-19, both waves")


def _style(ax: plt.Axes) -> None:
    ax.spines[["top", "right"]].set_visible(False)


def composition_figure(composition: pd.DataFrame) -> plt.Figure:
    """Figure 2: stacked bars of Barrier Composition, 2014 vs 2023, France vs the Comparison group.

    A respondent can cite several reasons, so a bar can exceed 100 %. Each bar
    is labelled with its unweighted n.
    """
    bars = [(area, wave) for area in (FRANCE, COMPARISON_GROUP) for wave in (BEFORE, AFTER)]
    cells = composition.set_index(["area", "wave", "indicator"])
    fig, ax = plt.subplots(figsize=(7, 3.6))
    left = [0.0] * len(bars)
    for reason in STACKED_REASONS:
        values = [cells.loc[(area, wave, reason), "estimate"] for area, wave in bars]
        grey, hatch = STACK_STYLE[reason]
        ax.barh(range(len(bars)), values, left=left, color=grey, hatch=hatch, edgecolor="black",
                linewidth=0.6, label=LABELS[reason])
        left = [start + value for start, value in zip(left, values)]
    labels = [f"{AREA_LABELS[area]} {wave}\n(n = {cells.loc[(area, wave, 'cost_barrier'), 'n']:,})"
              for area, wave in bars]
    ax.set_yticks(range(len(bars)), labels)
    ax.invert_yaxis()
    ax.set_xlabel("% of people with an Unmet healthcare need\n"
                  "(several reasons can be cited, so a bar can exceed 100 %)")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, frameon=False, fontsize=8)
    _style(ax)
    fig.tight_layout()
    return fig


def prevalence_by_country_figure(prevalence: pd.DataFrame,
                                 indicator: str = "unmet_healthcare_need") -> plt.Figure:
    """Figure 5: Prevalence by country and wave, with 95 % CIs.

    Countries are sorted by their 2023 Prevalence; the ESS-19 and the
    Comparison group come first. Each label carries the unweighted n of 2014 / 2023.
    """
    table = prevalence[prevalence["indicator"] == indicator].set_index(["area", "wave"])
    countries = (table.xs(AFTER, level="wave").drop([COMPARISON_GROUP, ESS19])
                 .sort_values("estimate", ascending=False).index.tolist())
    areas = [ESS19, COMPARISON_GROUP, *countries]
    fig, ax = plt.subplots(figsize=(7, 7.5))
    height = 0.4
    for offset, wave in ((-height / 2, BEFORE), (height / 2, AFTER)):
        rows = table.xs(wave, level="wave").loc[areas]
        grey, hatch = WAVE_STYLE[wave]
        errors = [rows["estimate"] - rows["ci_low"], rows["ci_high"] - rows["estimate"]]
        positions = [i + offset for i in range(len(areas))]
        ax.barh(positions, rows["estimate"], height=height, color=grey, hatch=hatch,
                edgecolor="black", linewidth=0.6, label=str(wave))
        ax.errorbar(rows["estimate"], positions, xerr=errors, fmt="none", ecolor="black",
                    elinewidth=0.8, capsize=2)
    labels = [f"{AREA_LABELS[area]} ({table.loc[(area, BEFORE), 'n']:,} / "
              f"{table.loc[(area, AFTER), 'n']:,})" for area in areas]
    ax.set_yticks(range(len(areas)), labels, fontsize=8)
    for tick in ax.get_yticklabels()[:2] + [ax.get_yticklabels()[areas.index(FRANCE)]]:
        tick.set_fontweight("bold")
    ax.axhline(1.5, color="black", linewidth=0.6, linestyle="--")
    ax.invert_yaxis()
    ax.set_xlabel(f"{LABELS[indicator]}, % of the population (95 % CI)")
    ax.set_ylabel("Unweighted n, 2014 / 2023")
    ax.legend(loc="lower right", frameon=False)
    _style(ax)
    fig.tight_layout()
    return fig


def save(fig: plt.Figure, path: Path, source: str) -> None:
    """Write the figure as PNG and its source line next to it, as ``<name>.source.md``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    path.with_suffix(".source.md").write_text(source + "\n", encoding="utf-8")
    plt.close(fig)
