"""Verify that the ESS raw data downloaded by the owner is complete and correct.

Run from the repository root:

    uv run verify-raw-data            # checks data/raw/
    uv run verify-raw-data --raw-dir some/other/folder

Prints one PASS/FAIL line per check, then the list of what to re-download,
and exits with status 1 if any check fails.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pyreadstat

DEFAULT_RAW_DIR = Path("data/raw")

# The 19 countries present in both ESS7 and ESS11 (see GLOSSARY.md).
ESS_19 = (
    "AT", "BE", "CH", "DE", "EE", "ES", "FI", "FR", "GB", "HU",
    "IE", "IL", "LT", "NL", "NO", "PL", "PT", "SE", "SI",
)

# Variables every analysis ticket relies on, in both rounds.
REQUIRED_VARIABLES = (
    # identification
    "cntry", "essround", "idno",
    # Unmet healthcare need and Barriers
    "medtrun", "medtrnp", "medtrnt", "medtroc", "medtrnl", "medtrwl",
    "medtrnaa", "medtroth", "medtrnu",
    # Healthcare need
    "health", "hlthhmp", "dshltgp", "dshltms",
    # social position and controls
    "hinctnta", "hincfel", "eisced", "mainact", "agea", "gndr", "domicil",
    "region", "brncntr",
    # weights
    "dweight", "pspwght", "pweight", "anweight",
)


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check: what was checked, whether it passed, what to do if not."""

    name: str
    passed: bool
    detail: str = ""
    fix: str = ""


def find_single_sav(folder: Path) -> tuple[Path | None, str]:
    """Return the only .sav file in ``folder``, or None and the reason."""
    if not folder.is_dir():
        return None, f"folder {folder} does not exist"
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() == ".sav")
    if not files:
        return None, f"no .sav file in {folder}"
    if len(files) > 1:
        names = ", ".join(p.name for p in files)
        return None, f"several .sav files in {folder} ({names}); keep only one"
    return files[0], ""


def check_readable(label: str, folder: Path, what_to_get: str) -> tuple[CheckResult, Path | None]:
    """Check that ``folder`` holds exactly one readable .sav file."""
    name = f"{label}: file present and readable"
    path, problem = find_single_sav(folder)
    if path is None:
        return CheckResult(name, False, problem, f"Download {what_to_get} and put it in {folder}/"), None
    try:
        pyreadstat.read_sav(str(path), metadataonly=True)
    except Exception as error:  # pyreadstat raises several error types
        return (
            CheckResult(name, False, f"{path.name} cannot be read ({error})",
                        f"Download {what_to_get} again; the file may be corrupt"),
            None,
        )
    return CheckResult(name, True, path.name), path


def read_columns(path: Path, wanted: list[str], available: list[str]) -> pd.DataFrame:
    """Read only the ``wanted`` columns that exist in the file."""
    columns = [c for c in wanted if c in available]
    frame, _ = pyreadstat.read_sav(str(path), usecols=columns, apply_value_formats=False)
    return frame


def check_countries(label: str, frame: pd.DataFrame, what_to_get: str) -> CheckResult:
    name = f"{label}: all ESS-19 countries present"
    if "cntry" not in frame.columns:
        return CheckResult(name, False, "variable cntry is missing, countries cannot be checked",
                           f"Download {what_to_get} with all variables")
    found = set(frame["cntry"].astype(str).str.strip())
    missing = [c for c in ESS_19 if c not in found]
    if missing:
        return CheckResult(name, False, f"missing countries: {', '.join(missing)}",
                           f"Download {what_to_get} for all countries "
                           f"(missing in {label}: {', '.join(missing)})")
    return CheckResult(name, True, f"{len(ESS_19)} countries found")


def distinct_values(frame: pd.DataFrame, column: str) -> list[str]:
    """Sorted distinct non-missing values of ``column``, as text (1.0 -> "1")."""
    values = frame[column].dropna()
    if pd.api.types.is_numeric_dtype(values):
        return sorted({f"{v:g}" for v in values})
    return sorted({str(v).strip() for v in values})


def check_round(label: str, frame: pd.DataFrame, expected: int, what_to_get: str) -> CheckResult:
    name = f"{label}: is ESS round {expected}"
    if "essround" not in frame.columns:
        return CheckResult(name, False, "variable essround is missing, the round cannot be checked",
                           f"Download {what_to_get} with all variables")
    rounds = distinct_values(frame, "essround")
    if rounds != [str(expected)]:
        return CheckResult(name, False, f"file contains round {', '.join(rounds) or 'none'}, "
                           f"expected {expected}",
                           f"Replace the {label} file with {what_to_get}")
    return CheckResult(name, True, f"essround = {expected}")


def check_edition(label: str, frame: pd.DataFrame, expected: str, what_to_get: str) -> CheckResult:
    name = f"{label}: is edition {expected}"
    if "edition" not in frame.columns:
        return CheckResult(name, True, "edition not recorded in the file; "
                           f"make sure you downloaded edition {expected}")
    editions = distinct_values(frame, "edition")
    if editions != [expected]:
        return CheckResult(name, False, f"file is edition {', '.join(editions) or 'unknown'}, "
                           f"expected {expected}",
                           f"Replace the {label} file with {what_to_get}")
    return CheckResult(name, True, f"edition = {expected}")


# anweight was added to the ESS7 integrated file in edition 2.3 (ESS Data Portal notice,
# 24 November 2023); older ESS7 editions lack it. The 2020 ESS weighting guide (v1.1)
# says to derive it as pspwght * pweight for rounds 1-8, which predates edition 2.3.
VARIABLE_NOTES = {
    ("ESS7 data", "anweight"): "anweight was added in edition 2.3; an older edition lacks it",
}


def check_variables(label: str, available: list[str], what_to_get: str) -> CheckResult:
    name = f"{label}: required variables present"
    missing = [v for v in REQUIRED_VARIABLES if v not in available]
    if missing:
        detail = f"missing variables: {', '.join(missing)}"
        notes = [VARIABLE_NOTES[(label, v)] for v in missing if (label, v) in VARIABLE_NOTES]
        if notes:
            detail += f" ({'; '.join(notes)})"
        return CheckResult(name, False, detail,
                           f"Download {what_to_get} with all variables "
                           f"(missing in {label}: {', '.join(missing)})")
    return CheckResult(name, True, f"{len(REQUIRED_VARIABLES)} variables found")


def check_wave(label: str, folder: Path, expected_round: int, expected_edition: str,
               what_to_get: str) -> tuple[list[CheckResult], pd.DataFrame | None, list[str]]:
    """Run every check on one round's integrated data file.

    Also returns the file's identification columns, for the SDDF join checks,
    and the names of all its variables.
    """
    readable, path = check_readable(label, folder, what_to_get)
    if path is None:
        return [readable], None, []
    _, meta = pyreadstat.read_sav(str(path), metadataonly=True)
    frame = read_columns(path, ["cntry", "idno", "essround", "edition"], meta.column_names)
    results = [
        readable,
        check_round(label, frame, expected_round, what_to_get),
        check_edition(label, frame, expected_edition, what_to_get),
        check_countries(label, frame, what_to_get),
        check_variables(label, meta.column_names, what_to_get),
    ]
    return results, frame, meta.column_names


def respondent_keys(frame: pd.DataFrame) -> pd.DataFrame:
    """The ESS-19 respondents' join keys (cntry, idno), normalised for comparison."""
    keys = pd.DataFrame({
        "cntry": frame["cntry"].astype(str).str.strip(),
        "idno": pd.to_numeric(frame["idno"], errors="coerce"),
    })
    return keys[keys["cntry"].isin(ESS_19)].drop_duplicates()


def countries_not_joining(wave: pd.DataFrame, sddf: pd.DataFrame) -> list[str]:
    """ESS-19 countries where some respondents of ``wave`` have no row in ``sddf``."""
    merged = respondent_keys(wave).merge(respondent_keys(sddf), how="left",
                                         on=["cntry", "idno"], indicator=True)
    unmatched = set(merged.loc[merged["_merge"] == "left_only", "cntry"])
    return [c for c in ESS_19 if c in unmatched]


ESS7_SDDF = "the ESS7 SDDF (sample design data file), SPSS format"
ESS11_SDDF = "the ESS11 SDDF (sample design data file), SPSS format"
DESIGN_VARIABLES = ("psu", "stratum")


def check_sddf(label: str, folder: Path, wave: pd.DataFrame | None,
               what_to_get: str) -> list[CheckResult]:
    """Check an SDDF: readable, holds psu and stratum, joins the wave on cntry + idno."""
    readable, path = check_readable(label, folder, what_to_get)
    if path is None:
        return [readable]
    _, meta = pyreadstat.read_sav(str(path), metadataonly=True)
    results = [readable]

    name = f"{label}: has {', '.join(DESIGN_VARIABLES)} and join keys cntry, idno"
    needed = [*DESIGN_VARIABLES, "cntry", "idno"]
    missing = [v for v in needed if v not in meta.column_names]
    if missing:
        results.append(CheckResult(name, False, f"missing variables: {', '.join(missing)}",
                                   f"Download {what_to_get} again with all variables "
                                   f"(missing: {', '.join(missing)})"))
        return results
    results.append(CheckResult(name, True))

    if wave is None or not {"cntry", "idno"} <= set(wave.columns):
        return results  # the data file problem is already reported
    sddf = read_columns(path, ["cntry", "idno"], meta.column_names)
    name = f"{label}: joins the data file on cntry + idno for the ESS-19"
    broken = countries_not_joining(wave, sddf)
    if broken:
        results.append(CheckResult(name, False,
                                   f"respondents without a design row in: {', '.join(broken)}",
                                   f"Download {what_to_get} for all countries, matching the "
                                   f"data file (no match in: {', '.join(broken)})"))
    else:
        results.append(CheckResult(name, True, "every ESS-19 respondent has a design row"))
    return results


def check_ess11_design(raw_dir: Path, wave: pd.DataFrame | None,
                       columns: list[str]) -> list[CheckResult]:
    """psu and stratum: in the ESS11 integrated file, or else in an ESS11 SDDF."""
    if wave is None:
        return []  # the data file problem is already reported
    name = f"ESS11 data: has {', '.join(DESIGN_VARIABLES)}"
    missing = [v for v in DESIGN_VARIABLES if v not in columns]
    if not missing:
        return [CheckResult(name, True, "in the integrated file")]
    sddf_folder = raw_dir / "ess11" / "sddf"
    sddf_present = sddf_folder.is_dir() and any(
        p.suffix.lower() == ".sav" for p in sddf_folder.iterdir())
    if sddf_present:
        return check_sddf("ESS11 SDDF", sddf_folder, wave, ESS11_SDDF)
    return [CheckResult(name, False,
                        f"missing variables: {', '.join(missing)}, and no ESS11 SDDF in {sddf_folder}",
                        f"Download the ESS11 integrated file with all variables, or "
                        f"{ESS11_SDDF} into {sddf_folder}/")]


def verify(raw_dir: Path) -> list[CheckResult]:
    """Run every check on ``raw_dir`` and return the results in order."""
    results: list[CheckResult] = []
    ess7_results, ess7, _ = check_wave("ESS7 data", raw_dir / "ess7" / "data", 7, "2.3",
                                       "the ESS7 integrated file, edition 2.3, SPSS format")
    results += ess7_results
    results += check_sddf("ESS7 SDDF", raw_dir / "ess7" / "sddf", ess7, ESS7_SDDF)
    ess11_results, ess11, ess11_columns = check_wave(
        "ESS11 data", raw_dir / "ess11" / "data", 11, "4.2",
        "the ESS11 integrated file, edition 4.2, SPSS format")
    results += ess11_results
    results += check_ess11_design(raw_dir, ess11, ess11_columns)
    return results


def format_report(results: list[CheckResult]) -> str:
    """One line per check, then what to do about each failure."""
    lines = []
    for result in results:
        status = "PASS" if result.passed else "FAIL"
        line = f"[{status}] {result.name}"
        if result.detail:
            line += f": {result.detail}"
        lines.append(line)
    failures = [r for r in results if not r.passed]
    lines.append("")
    if failures:
        lines.append(f"{len(failures)} check(s) failed. What to fix:")
        lines.extend(f"  - {r.fix}" for r in failures)
    else:
        lines.append(f"All {len(results)} checks passed. The raw data is ready.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR,
                        help=f"raw-data folder (default: {DEFAULT_RAW_DIR})")
    args = parser.parse_args(argv)
    results = verify(args.raw_dir)
    print(format_report(results))
    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
