"""Tests for the raw-data verification script, run on tiny synthetic .sav files."""

from pathlib import Path

import pandas as pd
import pyreadstat
import pytest

from ess_access.verify_raw_data import main

ESS_19 = [
    "AT", "BE", "CH", "DE", "EE", "ES", "FI", "FR", "GB", "HU",
    "IE", "IL", "LT", "NL", "NO", "PL", "PT", "SE", "SI",
]

REQUIRED_VARIABLES = [
    "medtrun", "medtrnp", "medtrnt", "medtroc", "medtrnl", "medtrwl",
    "medtrnaa", "medtroth", "medtrnu",
    "health", "hlthhmp", "dshltgp", "dshltms",
    "hinctnta", "hincfel", "eisced", "mainact", "mnactic", "agea", "gndr", "domicil",
    "region", "brncntr",
    "dweight", "pspwght", "pweight", "anweight",
]

RESPONDENTS_PER_COUNTRY = 2


def wave_frame(essround, edition, countries=ESS_19, drop=(), design=False):
    """Two respondents per country with every required variable."""
    rows = []
    for country in countries:
        for idno in range(1, RESPONDENTS_PER_COUNTRY + 1):
            row = {"cntry": country, "essround": essround, "idno": idno, "edition": edition}
            row.update({name: 1 for name in REQUIRED_VARIABLES})
            row["region"] = f"{country}1"
            if design:
                row["psu"] = idno
                row["stratum"] = 1
            rows.append(row)
    frame = pd.DataFrame(rows)
    return frame.drop(columns=list(drop))


def sddf_frame(countries=ESS_19, drop=()):
    rows = [
        {"cntry": country, "idno": idno, "psu": idno, "stratum": 1}
        for country in countries
        for idno in range(1, RESPONDENTS_PER_COUNTRY + 1)
    ]
    return pd.DataFrame(rows).drop(columns=list(drop))


def write_sav(frame, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pyreadstat.write_sav(frame, str(path))


@pytest.fixture
def raw_dir(tmp_path):
    """A complete, correct raw-data folder."""
    raw = tmp_path / "raw"
    write_sav(wave_frame(7, "2.3"), raw / "ess7" / "data" / "ESS7e02_3.sav")
    write_sav(sddf_frame(), raw / "ess7" / "sddf" / "ESS7SDDFe01_1.sav")
    write_sav(wave_frame(11, "4.2", design=True), raw / "ess11" / "data" / "ESS11e04_2.sav")
    return raw


def run(raw, capsys):
    exit_code = main(["--raw-dir", str(raw)])
    return exit_code, capsys.readouterr().out


def failing_checks(out):
    return [line for line in out.splitlines() if line.startswith("[FAIL]")]


def test_complete_correct_set_passes(raw_dir, capsys):
    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 0
    assert "FAIL" not in out
    assert "PASS" in out


def test_missing_ess19_country_fails_naming_the_country(raw_dir, capsys):
    without_israel = [c for c in ESS_19 if c != "IL"]
    write_sav(wave_frame(11, "4.2", countries=without_israel, design=True),
              raw_dir / "ess11" / "data" / "ESS11e04_2.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS11" in fail_lines[0]
    assert "IL" in fail_lines[0]


def test_missing_medtr_variable_fails_naming_the_variable(raw_dir, capsys):
    write_sav(wave_frame(7, "2.3", drop=["medtrwl"]), raw_dir / "ess7" / "data" / "ESS7e02_3.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS7" in fail_lines[0]
    assert "medtrwl" in fail_lines[0]


def test_wrong_round_fails(raw_dir, capsys):
    # An ESS10 file put where the ESS11 file belongs.
    write_sav(wave_frame(10, "4.2", design=True), raw_dir / "ess11" / "data" / "ESS11e04_2.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS11" in fail_lines[0]
    assert "round" in fail_lines[0]
    assert "10" in fail_lines[0]


def test_different_edition_fails_naming_both_editions(raw_dir, capsys):
    write_sav(wave_frame(7, "2.2"), raw_dir / "ess7" / "data" / "ESS7e02_3.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "edition" in fail_lines[0]
    assert "2.2" in fail_lines[0]
    assert "2.3" in fail_lines[0]


def test_missing_ess7_sddf_fails(raw_dir, capsys):
    (raw_dir / "ess7" / "sddf" / "ESS7SDDFe01_1.sav").unlink()

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS7 SDDF" in fail_lines[0]
    assert "SDDF" in out.split("What to fix:")[1]


def test_ess7_sddf_not_joining_for_a_country_fails_naming_it(raw_dir, capsys):
    without_portugal = [c for c in ESS_19 if c != "PT"]
    write_sav(sddf_frame(countries=without_portugal), raw_dir / "ess7" / "sddf" / "ESS7SDDFe01_1.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS7 SDDF" in fail_lines[0]
    assert "PT" in fail_lines[0]


def test_ess7_sddf_without_design_variables_fails_naming_them(raw_dir, capsys):
    write_sav(sddf_frame(drop=["stratum"]), raw_dir / "ess7" / "sddf" / "ESS7SDDFe01_1.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS7 SDDF" in fail_lines[0]
    assert "stratum" in fail_lines[0]


def test_ess11_without_design_variables_and_without_sddf_fails(raw_dir, capsys):
    write_sav(wave_frame(11, "4.2", design=False), raw_dir / "ess11" / "data" / "ESS11e04_2.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS11" in fail_lines[0]
    assert "psu" in fail_lines[0] and "stratum" in fail_lines[0]


def test_ess11_design_variables_in_an_ess11_sddf_pass(raw_dir, capsys):
    write_sav(wave_frame(11, "4.2", design=False), raw_dir / "ess11" / "data" / "ESS11e04_2.sav")
    write_sav(sddf_frame(), raw_dir / "ess11" / "sddf" / "ESS11SDDF.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 0, out
    assert "FAIL" not in out


def test_ess7_without_anweight_fails_and_points_to_edition_2_3(raw_dir, capsys):
    # anweight was added to the ESS7 integrated file in edition 2.3 (24 November 2023);
    # an older edition without the edition variable would otherwise slip through.
    frame = wave_frame(7, "2.3", drop=["anweight", "edition"])
    write_sav(frame, raw_dir / "ess7" / "data" / "ESS7e02_3.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "anweight" in fail_lines[0]
    assert "added in edition 2.3" in fail_lines[0]


def test_empty_raw_folder_fails_listing_every_file_to_download(tmp_path, capsys):
    exit_code, out = run(tmp_path / "raw", capsys)

    assert exit_code == 1
    to_fix = out.split("What to fix:")[1]
    assert "ESS7 integrated file" in to_fix
    assert "ESS7 SDDF" in to_fix
    assert "ESS11 integrated file" in to_fix


def test_unreadable_file_fails(raw_dir, capsys):
    (raw_dir / "ess11" / "data" / "ESS11e04_2.sav").write_bytes(b"not an SPSS file")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS11" in fail_lines[0] and "cannot be read" in fail_lines[0]


def test_ess7_sddf_with_duplicate_respondents_fails_naming_the_country(raw_dir, capsys):
    sddf = sddf_frame()
    duplicated = pd.concat([sddf, sddf[sddf["cntry"] == "FR"]], ignore_index=True)
    write_sav(duplicated, raw_dir / "ess7" / "sddf" / "ESS7SDDFe01_1.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert "ESS7 SDDF" in fail_lines[0]
    assert "FR" in fail_lines[0]


def truncate(path):
    """Simulate an interrupted download: the variable list survives, the rows do not."""
    data = path.read_bytes()
    path.write_bytes(data[: len(data) - 200])


@pytest.mark.parametrize("relative_path, label, download", [
    ("ess11/data/ESS11e04_2.sav", "ESS11 data", "ESS11 integrated file"),
    ("ess7/sddf/ESS7SDDFe01_1.sav", "ESS7 SDDF", "ESS7 SDDF"),
])
def test_truncated_file_fails_with_a_fix_and_other_checks_still_run(
        raw_dir, capsys, relative_path, label, download):
    truncate(raw_dir / relative_path)

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    assert label in fail_lines[0] and "rows cannot be read" in fail_lines[0]
    to_fix = out.split("What to fix:")[1]
    assert download in to_fix and "again" in to_fix
    # The rest of the report is still produced.
    assert "[PASS] ESS7 data: all ESS-19 countries present" in out
    assert "[PASS] ESS11 data: required variables present" in out


def with_bad_french_idno(frame, value):
    """Replace the idno of the first French respondent by an invalid value."""
    frame = frame.copy()
    if isinstance(value, str):
        frame["idno"] = frame["idno"].astype(str)
    else:
        frame["idno"] = frame["idno"].astype(float)
    target = (frame["cntry"] == "FR") & (frame["idno"].astype(str).isin(["1", "1.0"]))
    frame.loc[target, "idno"] = value
    return frame


@pytest.mark.parametrize("bad_in_data, bad_in_sddf", [
    (True, True),    # two invalid ids must not "match" each other
    (True, False),
    (False, True),
], ids=["both", "data-only", "sddf-only"])
@pytest.mark.parametrize("invalid", [("invalid-A", "invalid-B"), (float("nan"), float("nan"))],
                         ids=["non-numeric", "missing"])
def test_invalid_respondent_ids_fail_the_sddf_join_naming_country_and_file(
        raw_dir, capsys, bad_in_data, bad_in_sddf, invalid):
    data_value, sddf_value = invalid
    data = wave_frame(7, "2.3")
    sddf = sddf_frame()
    if bad_in_data:
        data = with_bad_french_idno(data, data_value)
    if bad_in_sddf:
        sddf = with_bad_french_idno(sddf, sddf_value)
    write_sav(data, raw_dir / "ess7" / "data" / "ESS7e02_3.sav")
    write_sav(sddf, raw_dir / "ess7" / "sddf" / "ESS7SDDFe01_1.sav")

    exit_code, out = run(raw_dir, capsys)

    assert exit_code == 1
    fail_lines = failing_checks(out)
    assert len(fail_lines) == 1
    line = fail_lines[0]
    assert "ESS7 SDDF: joins the data file" in line
    assert "invalid idno" in line and "FR" in line
    assert ("in the ESS7 data file: FR" in line) == bad_in_data
    assert ("in the SDDF: FR" in line) == bad_in_sddf
