"""Verify that the ESS raw data downloaded by the owner is complete and correct.

    uv run verify-raw-data            # checks data/raw/ of this repository
    uv run verify-raw-data --raw-dir some/other/folder

Prints one PASS/FAIL line per check, then the list of what to re-download,
and exits with status 1 if any check fails.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import pyreadstat

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW_DIR = REPO_ROOT / "data" / "raw"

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
    "hinctnta", "hincfel", "eisced", "mainact", "mnactic", "agea", "gndr", "domicil",
    "region", "brncntr",
    # weights
    "dweight", "pspwght", "pweight", "anweight",
)

DESIGN_VARIABLES = ("psu", "stratum")
JOIN_KEYS = ("cntry", "idno")


@dataclass(frozen=True)
class RoundFiles:
    """What the owner must download for one ESS round, and where it goes."""

    round: int
    edition: str
    variable_notes: dict[str, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        return f"ESS{self.round}"

    def folder(self, raw_dir: Path, kind: str) -> Path:
        return raw_dir / f"ess{self.round}" / kind

    @property
    def data_download(self) -> str:
        return f"the {self.label} integrated file, edition {self.edition}, SPSS format"

    @property
    def sddf_download(self) -> str:
        return f"the {self.label} SDDF (sample design data file), SPSS format"


ESS7 = RoundFiles(
    round=7,
    edition="2.3",
    # anweight was added to the ESS7 integrated file in edition 2.3 (ESS Data Portal
    # notice, 24 November 2023). The ESS weighting guide v1.1 (2020), which predates
    # that edition, says to derive it as pspwght * pweight for rounds 1-8.
    variable_notes={"anweight": "anweight was added in edition 2.3; an older edition lacks it"},
)
ESS11 = RoundFiles(round=11, edition="4.2")


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one check: what was checked, whether it passed, what to do if not."""

    name: str
    passed: bool
    detail: str = ""
    fix: str = ""


@dataclass(frozen=True)
class SavFile:
    """A readable .sav file: its path and the names of its variables."""

    path: Path
    columns: list[str]

    def read(self, wanted: list[str] | tuple[str, ...]) -> pd.DataFrame:
        """Read every row of the ``wanted`` columns that exist in the file.

        At least one column is always read, so that every row is decoded.
        """
        columns = [c for c in wanted if c in self.columns] or self.columns[:1]
        frame, _ = pyreadstat.read_sav(str(self.path), usecols=columns, apply_value_formats=False)
        return frame


def sav_files_in(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(p for p in folder.iterdir() if p.suffix.lower() == ".sav")


def open_single_sav(label: str, folder: Path, download: str) -> tuple[CheckResult, SavFile | None]:
    """Check that ``folder`` holds exactly one readable .sav file, and open it."""
    name = f"{label}: file present and readable"
    files = sav_files_in(folder)
    fix = f"Download {download} and put it in {folder}/"
    if not folder.is_dir():
        return CheckResult(name, False, f"folder {folder} does not exist", fix), None
    if not files:
        return CheckResult(name, False, f"no .sav file in {folder}", fix), None
    if len(files) > 1:
        names = ", ".join(p.name for p in files)
        return CheckResult(name, False, f"several .sav files in {folder} ({names})",
                           f"Keep only one .sav file in {folder}/"), None
    path = files[0]
    try:
        _, meta = pyreadstat.read_sav(str(path), metadataonly=True)
    except Exception as error:  # pyreadstat raises several error types
        return CheckResult(name, False, f"{path.name} cannot be read ({error})",
                           f"Download {download} again; the file may be corrupt"), None
    return CheckResult(name, True, path.name), SavFile(path, list(meta.column_names))


def read_rows(readable: CheckResult, sav: SavFile, wanted: list[str] | tuple[str, ...],
              download: str) -> tuple[pd.DataFrame | None, CheckResult]:
    """Read the rows of an opened file.

    A file whose variable list opens can still have rows that do not decode, for
    instance after an interrupted download. That turns the "readable" check into a FAIL.
    """
    try:
        return sav.read(wanted), readable
    except Exception as error:  # pyreadstat raises several error types
        return None, CheckResult(readable.name, False,
                                 f"{sav.path.name}: rows cannot be read ({error}); "
                                 "the download may be incomplete",
                                 f"Download {download} again; the file is incomplete or corrupt")


def missing_variables_result(name: str, missing: list[str], download: str,
                             note: str = "") -> CheckResult:
    detail = f"missing variables: {', '.join(missing)}"
    if note:
        detail += f" ({note})"
    return CheckResult(name, False, detail,
                       f"Download {download} with all variables (missing: {', '.join(missing)})")


def distinct_values(frame: pd.DataFrame, column: str) -> list[str]:
    """Sorted distinct non-missing values of ``column``, as text (1.0 -> "1")."""
    values = frame[column].dropna()
    if pd.api.types.is_numeric_dtype(values):
        return sorted({f"{v:g}" for v in values})
    return sorted({str(v).strip() for v in values})


def check_round_number(spec: RoundFiles, frame: pd.DataFrame) -> CheckResult:
    name = f"{spec.label} data: is ESS round {spec.round}"
    if "essround" not in frame.columns:
        return missing_variables_result(name, ["essround"], spec.data_download)
    rounds = distinct_values(frame, "essround")
    if rounds != [str(spec.round)]:
        return CheckResult(name, False,
                           f"file contains round {', '.join(rounds) or 'none'}, expected {spec.round}",
                           f"Replace the {spec.label} data file with {spec.data_download}")
    return CheckResult(name, True, f"essround = {spec.round}")


def check_edition(spec: RoundFiles, frame: pd.DataFrame) -> CheckResult:
    name = f"{spec.label} data: is edition {spec.edition}"
    if "edition" not in frame.columns:
        return CheckResult(name, True, "edition not recorded in the file; "
                           f"make sure you downloaded edition {spec.edition}")
    editions = distinct_values(frame, "edition")
    if editions != [spec.edition]:
        return CheckResult(name, False,
                           f"file is edition {', '.join(editions) or 'unknown'}, expected {spec.edition}",
                           f"Replace the {spec.label} data file with {spec.data_download}")
    return CheckResult(name, True, f"edition = {spec.edition}")


def check_countries(spec: RoundFiles, frame: pd.DataFrame) -> CheckResult:
    name = f"{spec.label} data: all ESS-19 countries present"
    if "cntry" not in frame.columns:
        return missing_variables_result(name, ["cntry"], spec.data_download)
    found = set(frame["cntry"].astype(str).str.strip())
    missing = [c for c in ESS_19 if c not in found]
    if missing:
        return CheckResult(name, False, f"missing countries: {', '.join(missing)}",
                           f"Download {spec.data_download} for all countries "
                           f"(missing: {', '.join(missing)})")
    return CheckResult(name, True, f"{len(ESS_19)} countries found")


def check_variables(spec: RoundFiles, columns: list[str]) -> CheckResult:
    name = f"{spec.label} data: required variables present"
    missing = [v for v in REQUIRED_VARIABLES if v not in columns]
    if missing:
        note = "; ".join(spec.variable_notes[v] for v in missing if v in spec.variable_notes)
        return missing_variables_result(name, missing, spec.data_download, note)
    return CheckResult(name, True, f"{len(REQUIRED_VARIABLES)} variables found")


def check_data_file(spec: RoundFiles, raw_dir: Path) -> tuple[list[CheckResult], SavFile | None, pd.DataFrame | None]:
    """Run every check on one round's integrated data file.

    Also returns the opened file and its identification columns, for the design checks.
    """
    readable, sav = open_single_sav(f"{spec.label} data", spec.folder(raw_dir, "data"),
                                    spec.data_download)
    if sav is None:
        return [readable], None, None
    frame, readable = read_rows(readable, sav, ["cntry", "idno", "essround", "edition"],
                                spec.data_download)
    results = [readable]
    if frame is not None:
        results += [
            check_round_number(spec, frame),
            check_edition(spec, frame),
            check_countries(spec, frame),
        ]
    results.append(check_variables(spec, sav.columns))
    return results, sav, frame


def respondent_keys(frame: pd.DataFrame) -> pd.DataFrame:
    """The ESS-19 respondents' join keys (cntry, idno), normalised for comparison.

    A missing or non-numeric idno becomes NaN: see ``countries_with_invalid_ids``.
    """
    keys = pd.DataFrame({
        "cntry": frame["cntry"].astype(str).str.strip(),
        "idno": pd.to_numeric(frame["idno"], errors="coerce"),
    })
    return keys[keys["cntry"].isin(ESS_19)]


def countries_with_invalid_ids(keys: pd.DataFrame) -> list[str]:
    """ESS-19 countries with a missing or non-numeric idno: such a respondent cannot be joined."""
    invalid = set(keys.loc[keys["idno"].isna(), "cntry"])
    return [c for c in ESS_19 if c in invalid]


def countries_with_duplicates(keys: pd.DataFrame) -> list[str]:
    duplicated = set(keys.loc[keys.duplicated(list(JOIN_KEYS)), "cntry"])
    return [c for c in ESS_19 if c in duplicated]


def countries_not_joining(data_keys: pd.DataFrame, sddf_keys: pd.DataFrame) -> list[str]:
    """ESS-19 countries where some respondents in the data have no row in the SDDF.

    Only meaningful once both inputs are free of invalid ids: pandas matches NaN keys.
    """
    merged = data_keys.drop_duplicates().merge(sddf_keys.drop_duplicates(), how="left",
                                               on=list(JOIN_KEYS), indicator=True)
    unmatched = set(merged.loc[merged["_merge"] == "left_only", "cntry"])
    return [c for c in ESS_19 if c in unmatched]


def check_sddf(spec: RoundFiles, raw_dir: Path, data: pd.DataFrame | None) -> list[CheckResult]:
    """Check an SDDF: readable, holds psu and stratum, one row per respondent of the data."""
    label = f"{spec.label} SDDF"
    readable, sav = open_single_sav(label, spec.folder(raw_dir, "sddf"), spec.sddf_download)
    if sav is None:
        return [readable]
    rows, readable = read_rows(readable, sav, JOIN_KEYS, spec.sddf_download)
    results = [readable]

    name = f"{label}: has {', '.join(DESIGN_VARIABLES)} and join keys {', '.join(JOIN_KEYS)}"
    missing = [v for v in (*DESIGN_VARIABLES, *JOIN_KEYS) if v not in sav.columns]
    if missing:
        results.append(missing_variables_result(name, missing, spec.sddf_download))
        return results
    results.append(CheckResult(name, True))

    if rows is None or data is None or not set(JOIN_KEYS) <= set(data.columns):
        return results  # the file problem is already reported
    data_keys = respondent_keys(data)
    sddf_keys = respondent_keys(rows)
    name = f"{label}: joins the data file on cntry + idno for the ESS-19"
    invalid_in_data = countries_with_invalid_ids(data_keys)
    invalid_in_sddf = countries_with_invalid_ids(sddf_keys)
    if invalid_in_data or invalid_in_sddf:
        where, fixes = [], []
        if invalid_in_data:
            where.append(f"in the {spec.label} data file: {', '.join(invalid_in_data)}")
            fixes.append(spec.data_download)
        if invalid_in_sddf:
            where.append(f"in the SDDF: {', '.join(invalid_in_sddf)}")
            fixes.append(spec.sddf_download)
        results.append(CheckResult(name, False,
                                   f"invalid idno (missing or not a number) {'; '.join(where)}",
                                   f"Download {' and '.join(fixes)} again "
                                   f"(invalid idno {'; '.join(where)})"))
        return results
    duplicated = countries_with_duplicates(sddf_keys)
    broken = countries_not_joining(data_keys, sddf_keys)
    if duplicated:
        results.append(CheckResult(name, False,
                                   f"several design rows for one respondent in: {', '.join(duplicated)}",
                                   f"Download {spec.sddf_download} again "
                                   f"(duplicate respondents in: {', '.join(duplicated)})"))
    elif broken:
        results.append(CheckResult(name, False,
                                   f"respondents without a design row in: {', '.join(broken)}",
                                   f"Download {spec.sddf_download} for all countries, matching the "
                                   f"data file (no match in: {', '.join(broken)})"))
    else:
        results.append(CheckResult(name, True, "every ESS-19 respondent has one design row"))
    return results


def check_ess11_design(raw_dir: Path, sav: SavFile | None,
                       data: pd.DataFrame | None) -> list[CheckResult]:
    """psu and stratum: in the ESS11 integrated file, or else in an ESS11 SDDF."""
    if sav is None:
        return []  # the data file problem is already reported
    name = f"{ESS11.label} data: has {', '.join(DESIGN_VARIABLES)}"
    missing = [v for v in DESIGN_VARIABLES if v not in sav.columns]
    if not missing:
        return [CheckResult(name, True, "in the integrated file")]
    sddf_folder = ESS11.folder(raw_dir, "sddf")
    if sav_files_in(sddf_folder):
        return check_sddf(ESS11, raw_dir, data)
    return [CheckResult(name, False,
                        f"missing variables: {', '.join(missing)}, and no ESS11 SDDF in {sddf_folder}",
                        f"Download {ESS11.data_download} with all variables, or "
                        f"{ESS11.sddf_download} into {sddf_folder}/")]


def verify(raw_dir: Path) -> list[CheckResult]:
    """Run every check on ``raw_dir`` and return the results in order."""
    ess7_results, _, ess7_data = check_data_file(ESS7, raw_dir)
    ess11_results, ess11_sav, ess11_data = check_data_file(ESS11, raw_dir)
    return [
        *ess7_results,
        *check_sddf(ESS7, raw_dir, ess7_data),
        *ess11_results,
        *check_ess11_design(raw_dir, ess11_sav, ess11_data),
    ]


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
