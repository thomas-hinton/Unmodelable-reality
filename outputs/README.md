# Exported outputs

Figures (`figures/`) and tables (`tables/`) exported by the analysis notebooks. The report includes them from here; they are never copy-pasted into it. They hold aggregate results only, never respondent-level data.

Each figure `name.png` (or `name.svg`, for a vector figure such as Figure 1) comes with `name.source.md`, its source line (editions, weighting, N; Figure 1, which shows no data, names the questionnaires instead), which the report includes under the figure.

The annex tables of the report (`tables/annex_*.md`) are Markdown renderings of these CSVs, written by `uv run annex-tables` (`src/ess_access/annex.py`); rerun it after the notebooks whenever a table changes.
