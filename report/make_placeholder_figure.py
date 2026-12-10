"""Write the placeholder figure the report skeleton includes.

It only proves that a figure exported to outputs/figures/ renders in the
report with its title and source line. The analysis notebooks will export the
real figures to the same folder.

Run from the repository root:

    uv run python report/make_placeholder_figure.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

OUTPUT = Path(__file__).resolve().parent.parent / "outputs" / "figures" / "placeholder.png"


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    # The title and source line are written in the report, not in the image.
    fig, ax = plt.subplots(figsize=(6, 2.8))
    labels = ["Cost barrier", "Waiting barrier", "Geographic barrier"]
    values = [1, 2, 3]
    # Black and white: grey levels and hatches, no colour coding.
    for i, (value, hatch) in enumerate(zip(values, ["", "///", "..."])):
        ax.barh(i, value, color="0.75", edgecolor="black", hatch=hatch)
    ax.set_yticks(range(len(labels)), labels)
    ax.set_xlabel("Placeholder values (no data)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUTPUT, dpi=300)
    print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()
