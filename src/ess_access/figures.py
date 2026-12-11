"""Figures for the report, drawn from the estimation tables.

Every figure is readable in black and white (grey levels and hatches, never
colour alone). The title that states the finding is the caption, written in the
report; the source line is exported next to the figure by ``source_line`` so
that its N comes from the data. Figures are checked by running the notebook and
rendering the report (spec #2). The exception is Figure 1, the operationalisation
diagram: it shows no data, so its source line is fixed and has no N, and its
content (``OPERATIONALISATION``) is tested against the preparation module.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
import pandas as pd

from ess_access.estimate import AFTER, BEFORE, COMPARISON_GROUP, ESS19, FRANCE, GRADIENT_BARRIERS, H4Verdict
from ess_access.prepare import BARRIER_ITEMS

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
ESS11_EDITION = "ESS11 ed. 4.2"


def source_line(weighting: str, n: int, base: str, editions: str = EDITIONS) -> str:
    """The source line printed under a figure, in the report convention."""
    return f"Source: {editions}, weighted ({weighting}), N = {n:,} {base}."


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


def social_gradient_source(by_group: pd.DataFrame) -> str:
    """Source line of Figure 3: N = the respondents of France 2023 whose Barriers are known."""
    income = by_group[(by_group["group"] == "income_quintile") & (by_group["indicator"] == "waiting_barrier")]
    return source_line("pspwght", int(income["n"].sum()),
                       "respondents in France, 2023, whose Barriers are known", ESS11_EDITION)


def average_predictions_source(n: int) -> str:
    """Source line of Figure 6: N = the respondents of the ESS-19 2023 models."""
    return source_line("anweight", n, "respondents in the ESS-19, 2023 (complete cases of the models)",
                       ESS11_EDITION)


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
    """Write the figure (PNG, or SVG for a vector figure) and its source line next to it, as ``<name>.source.md``.

    An SVG is written without a date and with fixed ids, so that it only
    changes in git when the figure does.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".svg":
        with plt.rc_context({"svg.hashsalt": "ess-access"}):
            fig.savefig(path, metadata={"Date": None})
    else:
        fig.savefig(path, dpi=300)
    path.with_suffix(".source.md").write_text(source + "\n", encoding="utf-8")
    plt.close(fig)


BARRIER_STYLE = {"cost_barrier": ("0.15", "", "s"), "waiting_barrier": ("1.0", "///", "o")}  # fill, hatch, marker
GROUP_TITLES = {"income_quintile": "Income quintile (national deciles)", "education": "Education"}


def social_gradient_figure(by_group: pd.DataFrame) -> plt.Figure:
    """Figure 3: Cost and Waiting barrier Prevalence by income quintile and education, with 95 % CIs.

    One panel per group (from ``prevalence_by_group``); each level is labelled
    with its unweighted n. Income "not declared" is shown as a level of its own.
    A Prevalence of exactly 0 is marked "0"; CIs are drawn from 0 at the lowest.
    """
    groups = list(dict.fromkeys(by_group["group"]))
    sizes = [by_group[by_group["group"] == group]["level"].nunique() for group in groups]
    fig, axes = plt.subplots(1, len(groups), figsize=(7, 3.4), sharey=True,
                             gridspec_kw={"width_ratios": sizes}, squeeze=False)
    width = 0.38
    for ax, group in zip(axes[0], groups):
        rows = by_group[by_group["group"] == group]
        levels = list(dict.fromkeys(rows["level"]))
        for offset, barrier in zip((-width / 2, width / 2), GRADIENT_BARRIERS):
            cells = rows[rows["indicator"] == barrier].set_index("level").loc[levels]
            grey, hatch, _ = BARRIER_STYLE[barrier]
            positions = [i + offset for i in range(len(levels))]
            ax.bar(positions, cells["estimate"], width=width, color=grey, hatch=hatch, edgecolor="black",
                   linewidth=0.6, label=LABELS[barrier])
            # The symmetric Taylor CI of a very small share can dip below 0: drawn from 0.
            ax.errorbar(positions, cells["estimate"],
                        yerr=[cells["estimate"] - cells["ci_low"].clip(lower=0),
                              cells["ci_high"] - cells["estimate"]],
                        fmt="none", ecolor="black", elinewidth=0.8, capsize=2)
            for position, estimate in zip(positions, cells["estimate"]):
                if estimate == 0:  # an empty bar would read as missing data
                    ax.annotate("0", (position, 0), xytext=(0, 2), textcoords="offset points",
                                ha="center", va="bottom", fontsize=7)
        n = rows[rows["indicator"] == GRADIENT_BARRIERS[0]].set_index("level")["n"]
        ax.set_xticks(range(len(levels)), [f"{level}\n(n = {n[level]:,})".replace("not declared", "not\ndeclared")
                                           for level in levels], fontsize=7)
        ax.set_title(GROUP_TITLES.get(group, group), fontsize=9)
        _style(ax)
    axes[0][0].set_ylabel("% of the population (95 % CI)")
    axes[0][0].legend(loc="upper right", frameon=False, fontsize=8)
    fig.tight_layout()
    return fig


def average_predictions_figure(predictions: pd.DataFrame) -> plt.Figure:
    """Figure 6: predicted Cost and Waiting barrier Prevalence by income quintile, ESS-19 2023.

    ``predictions`` stacks ``LogitModel.average_predictions`` of both models,
    with an ``outcome`` column; the other predictors keep their observed values.
    The quintiles are joined by a line; income "not declared", which has no
    rank, stands apart.
    """
    fig, ax = plt.subplots(figsize=(6, 3.2))
    for shift, barrier in zip((-0.08, 0.08), GRADIENT_BARRIERS):
        rows = predictions[predictions["outcome"] == barrier].reset_index(drop=True)
        levels = list(rows["level"])
        _, _, marker = BARRIER_STYLE[barrier]
        ranked = rows["level"].str.fullmatch(r"Q\d")
        style = {"fmt": marker, "color": "black", "capsize": 2, "elinewidth": 0.8,
                 "markerfacecolor": "black" if barrier == "cost_barrier" else "white"}
        for part, line in ((rows[ranked], "-" if barrier == "cost_barrier" else "--"), (rows[~ranked], "none")):
            ax.errorbar(part.index + shift, part["estimate"],
                        yerr=[part["estimate"] - part["ci_low"].clip(lower=0), part["ci_high"] - part["estimate"]],
                        linestyle=line, label=LABELS[barrier] if line != "none" else None, **style)
    ax.axvline(ranked.sum() - 0.5, color="black", linewidth=0.6, linestyle=":")
    ax.set_xticks(range(len(levels)), levels, fontsize=8)
    ax.set_xlabel("Income quintile (everyone set to the quintile, other predictors as observed)")
    ax.set_ylabel("Predicted % of the population\n(95 % CI)")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, fontsize=8)
    _style(ax)
    fig.tight_layout()
    return fig


def country_scatter_source(country_table: pd.DataFrame) -> str:
    """Source line of Figure 4: N = the bases of the 19 countries in both waves."""
    bases = country_table[country_table["indicator"] == "cost_barrier"]
    return source_line("pspwght within each country", int(bases["n"].sum()),
                       "respondents of the ESS-19 with an Unmet healthcare need and known reasons, both waves")


# Where a country label may sit around its 2023 point, in points, tried in this order.
_LABEL_OFFSETS = ((4, 3), (4, -10), (-4, 3), (-4, -10), (4, 10), (-4, 10), (4, -17), (-4, -17))


def _place_labels(ax: plt.Axes, labels: list[tuple[str, float, float, dict]]) -> None:
    """Write each label next to its point at the first offset where it overlaps no label already placed."""
    renderer = ax.figure.canvas.get_renderer()
    background = {"boxstyle": "square,pad=0.05", "facecolor": "white", "edgecolor": "none", "alpha": 0.8}

    def write(text, x, y, offset, style):
        return ax.annotate(text, (x, y), xytext=offset, textcoords="offset points", ha="left" if offset[0] > 0
                           else "right", va="bottom", zorder=3.5, bbox=background, **style)

    placed = []
    for text, x, y, style in labels:
        for offset in _LABEL_OFFSETS:
            label = write(text, x, y, offset, style)
            box = label.get_window_extent(renderer).expanded(1.05, 1.1)
            if not any(box.overlaps(other) for other in placed):
                break
            label.remove()
        else:  # no free place: the first one, overlap and all
            label = write(text, x, y, _LABEL_OFFSETS[0], style)
            box = label.get_window_extent(renderer)
        placed.append(box)


def country_scatter_figure(country_table: pd.DataFrame, verdicts: dict[int, H4Verdict]) -> plt.Figure:
    """Figure 4: Cost vs Waiting barrier Composition by country, one arrow from 2014 to 2023.

    ``country_table`` is ``estimate.country_composition``; ``verdicts`` (by
    wave) give the cross-country Spearman r printed in the legend. 2014 is an
    open circle, 2023 a filled one; France is drawn in black and bold, the other
    countries in grey. Each country is labelled at its 2023 point.
    """
    compositions = country_table.pivot(index=["area", "wave"], columns="indicator", values="estimate")
    countries = sorted(country_table["area"].unique(), key=lambda cntry: cntry == FRANCE, reverse=True)
    fig, ax = plt.subplots(figsize=(6.5, 5.2))
    labels = []
    for cntry in countries:
        if not {(cntry, BEFORE), (cntry, AFTER)} <= set(compositions.index):
            continue
        start, end = compositions.loc[(cntry, BEFORE)], compositions.loc[(cntry, AFTER)]
        france = cntry == FRANCE
        colour, width, size = ("black", 1.6, 7) if france else ("0.5", 0.8, 5)
        ax.annotate("", xy=(end["cost_barrier"], end["waiting_barrier"]),
                    xytext=(start["cost_barrier"], start["waiting_barrier"]),
                    arrowprops={"arrowstyle": "-|>", "color": colour, "lw": width, "shrinkA": 3, "shrinkB": 3},
                    zorder=3 if france else 2)
        ax.plot(start["cost_barrier"], start["waiting_barrier"], "o", markerfacecolor="white",
                markeredgecolor=colour, markersize=size, zorder=4)
        ax.plot(end["cost_barrier"], end["waiting_barrier"], "o", color=colour, markersize=size, zorder=4)
        style = ({"fontsize": 9, "fontweight": "bold", "color": "black"} if france
                 else {"fontsize": 7, "color": "0.25"})
        labels.append((AREA_LABELS[cntry] if france else cntry, end["cost_barrier"], end["waiting_barrier"], style))
    ax.plot([], [], "o", markerfacecolor="white", markeredgecolor="black",
            label=f"{BEFORE} (Spearman r = {verdicts[BEFORE].spearman_r:.2f})")
    ax.plot([], [], "o", color="black", label=f"{AFTER} (Spearman r = {verdicts[AFTER].spearman_r:.2f})")
    ax.set_xlabel("Cost barrier, % of people with an Unmet healthcare need")
    ax.set_ylabel("Waiting barrier, % of people with an Unmet healthcare need")
    ax.set_xlim(left=0)
    ax.legend(loc="lower left", frameon=False, fontsize=8,
              title="Arrow: 2014 to 2023; France in black", title_fontsize=8)
    _style(ax)
    fig.tight_layout()
    _place_labels(ax, labels)  # after the layout, so that the label boxes are final
    return fig


# Figure 1: the operationalisation of Access to healthcare (Lazarsfeld 1958).

CONCEPT_NAME = "Access to\nhealthcare"
CONCEPT_DEFINITION = "the effective\npossibility of\ngetting a medical\nconsultation or\ntreatment when\none needs it"


@dataclass(frozen=True)
class Dimension:
    """One row of Figure 1: a dimension, the ESS items that indicate it and the index built from them.

    ``filtered`` marks the reasons, asked only of people with an Unmet
    healthcare need. ``indicator`` replaces the plain list of items when the
    wording matters; ``items`` is always what the preparation module reads.
    """

    name: str
    items: tuple[str, ...]
    index: str
    filtered: bool = False
    indicator: str | None = None

    @property
    def indicator_text(self) -> str:
        return self.indicator or ", ".join(self.items)


OPERATIONALISATION = (
    Dimension("Unmet healthcare\nneed", ("medtrun",), "Unmet healthcare need (yes / no)",
              indicator='medtrun: "unable to get" care\n(not "forgone" care)'),
    Dimension("Cost barrier", BARRIER_ITEMS["cost_barrier"], "Cost barrier", filtered=True),
    Dimension("Waiting barrier", BARRIER_ITEMS["waiting_barrier"], "Waiting barrier = medtrwl OR medtrnaa", filtered=True),
    Dimension("Geographic barrier", BARRIER_ITEMS["geographic_barrier"], "Geographic barrier", filtered=True),
    Dimension("Supply barrier", BARRIER_ITEMS["supply_barrier"],
              "Supply barrier = Waiting OR Geographic\n(robustness)", filtered=True),
    Dimension("Patient-side barriers", ("medtrnt", "medtroc"), "Time off work; other commitments",
              filtered=True),
    Dimension("Healthcare need\n(control)", ("health", "hlthhmp"), "Self-rated health; limitation in daily activities"),
    Dimension("Actual use of care", ("dshltgp", "dshltms"), "Saw a GP; saw a specialist"),
    Dimension("Social stratification", ("hinctnta", "hincfel", "eisced", "domicil", "agea", "gndr", "mnactic",
                                        "brncntr"),
              "Income quintile, education, rural vs urban,\nage group, gender, activity, born in country",
              indicator="hinctnta / hincfel, eisced, domicil,\nagea, gndr, mnactic, brncntr"),
    Dimension("Context (H4)", ("cntry",), "Country (contextual property)"),
)

OPERATIONALISATION_SOURCE = (
    "Source: ESS7 source main questionnaire and ESS11 source questionnaires (care items E13–E15 / D13–D15); "
    "variable names of ESS7 ed. 2.3 and ESS11 ed. 4.2. Steps after @lazarsfeld1958."
)


def operationalisation_figure() -> plt.Figure:
    """Figure 1: imagery -> dimensions -> indicators -> indices, one row per ``OPERATIONALISATION`` dimension.

    Black and white only: the reasons asked only of people with an Unmet
    healthcare need sit in a dashed, light-grey band labelled as the filter.
    Meant to be saved as SVG and printed about a third of a page high.
    """
    rows = len(OPERATIONALISATION)
    fig = plt.figure(figsize=(6.5, 3.4))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, 100)
    ax.set_ylim(rows + 1.95, -0.1)  # one unit per row; top rows hold the headers
    ax.axis("off")
    columns = {"concept": (0.3, 14), "dimension": (16.5, 18), "indicator": (37, 24), "index": (63.5, 36)}
    headers = {"concept": "1. Imagery", "dimension": "2. Dimensions",
               "indicator": "3. Indicators (ESS items)", "index": "4. Indices"}
    for key, (x, width) in columns.items():
        ax.text(x + width / 2, 0.35, headers[key], ha="center", va="center", fontsize=7.5, fontweight="bold")
    top = 1.0  # y of the first row's top edge

    def row_y(i: int) -> float:
        return top + i + (0.55 if i > 0 else 0) + (0.25 if not OPERATIONALISATION[i].filtered and i > 0 else 0)

    filtered = [i for i, d in enumerate(OPERATIONALISATION) if d.filtered]
    band_top, band_bottom = row_y(filtered[0]) - 0.45, row_y(filtered[-1]) + 1.0
    ax.add_patch(Rectangle((15.6, band_top), 84.0, band_bottom - band_top, facecolor="0.9", edgecolor="black",
                           linestyle="--", linewidth=0.7, zorder=0))
    ax.text(16.3, band_top + 0.22, "Filter: Barriers (E15 / D15) asked only if medtrun = 1 at E14 / D14, "
            "i.e. only of people with an Unmet healthcare need", fontsize=6.3, fontstyle="italic", va="center")
    box = {"boxstyle": "round,pad=0,rounding_size=0.25", "facecolor": "white", "edgecolor": "black",
           "linewidth": 0.6}
    height = 0.8
    for i, dim in enumerate(OPERATIONALISATION):
        y = row_y(i)
        cells = {"dimension": dim.name, "indicator": dim.indicator_text, "index": dim.index}
        for key, text in cells.items():
            x, width = columns[key]
            ax.add_patch(FancyBboxPatch((x, y), width, height, **box))
            ax.text(x + 0.8, y + height / 2, text, va="center", ha="left", fontsize=6.3, linespacing=1.05,
                    fontweight="bold" if key == "dimension" else "normal",
                    family="monospace" if key == "indicator" and dim.indicator is None else None)
        for start, end in (("dimension", "indicator"), ("indicator", "index")):
            x0 = columns[start][0] + columns[start][1]
            ax.annotate("", xy=(columns[end][0], y + height / 2), xytext=(x0, y + height / 2),
                        arrowprops={"arrowstyle": "-|>", "color": "black", "lw": 0.6, "mutation_scale": 6})
        x_concept = columns["concept"][0] + columns["concept"][1]
        ax.plot([x_concept, x_concept + 1.5, x_concept + 1.5, columns["dimension"][0]],
                [(top + row_y(rows - 1) + height) / 2] * 2 + [y + height / 2] * 2, color="black", lw=0.5)
    x, width = columns["concept"]
    concept_top, concept_bottom = top, row_y(rows - 1) + height
    ax.add_patch(FancyBboxPatch((x, concept_top), width, concept_bottom - concept_top,
                                **{**box, "linewidth": 1.0}))
    ax.text(x + width / 2, (concept_top + concept_bottom) / 2 - 1.1, CONCEPT_NAME, ha="center", va="center",
            fontsize=8, fontweight="bold")
    ax.text(x + width / 2, (concept_top + concept_bottom) / 2 + 0.7, CONCEPT_DEFINITION, ha="center", va="center",
            fontsize=6.3, fontstyle="italic", linespacing=1.1)
    return fig
