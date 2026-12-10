"""Tests for the preparation module, run on tiny synthetic .sav files.

Each test writes an ESS7 file, its SDDF and an ESS11 file with a handful of
respondents, then builds the analysis dataset from them, as the notebook does
from the real files.
"""

import math

import pandas as pd
import pyreadstat
import pytest

from ess_access.prepare import build_analysis_dataset, count_table, write_analysis_dataset

REASON_ITEMS = ["medtrnp", "medtrnt", "medtroc", "medtrnl", "medtrwl", "medtrnaa", "medtroth"]
REASON_FLAGS = ["medtrnap", "medtrref", "medtrdk", "medtrna"]
BARRIERS = ["cost_barrier", "waiting_barrier", "geographic_barrier", "supply_barrier"]

# Missing codes declared as SPSS user-missing values, as in the real files.
DECLARED_MISSING = {
    "medtrun": [7, 8, 9], "medtrnu": [{"lo": 6, "hi": 9}], "health": [7, 8, 9], "hlthhmp": [7, 8, 9],
    "hinctnta": [77, 88, 99], "hincfel": [7, 8, 9], "eisced": [77, 88, 99],
    "mnactic": [66, 77, 88], "agea": [999], "gndr": [9], "domicil": [7, 8, 9],
    "brncntr": [7, 8, 9],
}


def respondent(cntry="FR", idno=1, **answers):
    """A valid respondent without an Unmet healthcare need; ``answers`` override."""
    row = {
        "cntry": cntry, "idno": idno,
        "medtrun": 2, "medtrnu": 2,
        **{item: 0 for item in REASON_ITEMS}, **{flag: 0 for flag in REASON_FLAGS},
        "health": 2, "hlthhmp": 3, "dshltgp": 0, "dshltms": 0,
        "dshltref": 0, "dshltdk": 0, "dshltna": 0,
        "hinctnta": 5, "hincfel": 2, "eisced": 4, "mnactic": 1, "agea": 40, "gndr": 1,
        "domicil": 3, "brncntr": 1,
        "dweight": 1.0, "pspwght": 1.1, "pweight": 0.5, "anweight": 0.55,
    }
    if row["medtrun"] == 2 and "medtrnap" not in answers:
        row["medtrnap"] = 1
    row.update(answers)
    return row


def unmet(cntry="FR", idno=1, **reasons):
    """A respondent with an Unmet healthcare need who marked ``reasons`` (item=1)."""
    return respondent(cntry, idno, **{"medtrun": 1, "medtrnu": 6, "medtrnap": 0, **reasons})


def write_sav(rows, path, declare_missing=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(rows)
    missing = {k: v for k, v in DECLARED_MISSING.items() if k in frame} if declare_missing else None
    pyreadstat.write_sav(frame, str(path), missing_ranges=missing)


def build(tmp_path, ess7=(), ess11=(), sddf=None, declare_missing=True):
    """Write the three raw files and build the analysis dataset from them.

    ``ess7`` and ``ess11`` are lists of respondent rows. The SDDF defaults to one
    design row per ESS7 respondent, with psu = 100 + idno and stratum = 10 + idno.
    ESS11 rows get psu = 200 + idno, stratum = 20 + idno and a face-to-face mode
    unless they set their own.
    """
    raw = tmp_path / "raw"
    ess7 = [{"essround": 7, **row} for row in (ess7 or [respondent()])]
    ess11 = [{"essround": 11, "psu": 200 + row["idno"], "stratum": 20 + row["idno"], "mode": 1, **row}
             for row in (ess11 or [respondent()])]
    if sddf is None:
        sddf = [{"cntry": r["cntry"], "idno": r["idno"], "psu": 100 + r["idno"],
                 "stratum": 10 + r["idno"]} for r in ess7]
    write_sav(ess7, raw / "ess7" / "data" / "ESS7e02_3.sav", declare_missing)
    write_sav(sddf, raw / "ess7" / "sddf" / "ESS7SDDFe1_2.sav")
    write_sav(ess11, raw / "ess11" / "data" / "ESS11e04_2.sav", declare_missing)
    return build_analysis_dataset(raw)


def only(dataset, wave, cntry="FR", idno=1):
    rows = dataset[(dataset["wave"] == wave) & (dataset["cntry"] == cntry) & (dataset["idno"] == idno)]
    assert len(rows) == 1
    return rows.iloc[0]


def is_missing(value):
    return value is None or value is pd.NA or (isinstance(value, float) and math.isnan(value))


def test_respondent_without_unmet_need_gets_zero_on_every_barrier(tmp_path):
    dataset = build(tmp_path, ess7=[respondent()])

    row = only(dataset, 2014)
    assert row["unmet_healthcare_need"] == 0
    for barrier in BARRIERS:
        assert row[barrier] == 0, barrier


@pytest.mark.parametrize("code", [7, 8, 9])
@pytest.mark.parametrize("declare_missing", [True, False], ids=["declared", "undeclared"])
def test_missing_unmet_healthcare_need_code_is_missing_never_no(tmp_path, code, declare_missing):
    # Not routed to the reasons, so the file says 0 ("Not marked") on every item.
    dataset = build(tmp_path, ess11=[respondent(medtrun=code, medtrnu=code, medtrnap=1)],
                    declare_missing=declare_missing)

    row = only(dataset, 2023)
    assert is_missing(row["unmet_healthcare_need"])
    for barrier in BARRIERS:
        assert is_missing(row[barrier]), barrier


def test_respondent_citing_cost_and_waiting_counts_in_both(tmp_path):
    dataset = build(tmp_path, ess7=[unmet(medtrnp=1, medtrwl=1)])

    row = only(dataset, 2014)
    assert row["unmet_healthcare_need"] == 1
    assert row["cost_barrier"] == 1
    assert row["waiting_barrier"] == 1
    assert row["geographic_barrier"] == 0


@pytest.mark.parametrize(
    ("reasons", "waiting", "geographic", "supply"),
    [
        ({"medtrwl": 1}, 1, 0, 1),
        ({"medtrnaa": 1}, 1, 0, 1),
        ({"medtrwl": 1, "medtrnaa": 1}, 1, 0, 1),
        ({"medtrnl": 1}, 0, 1, 1),
        ({"medtrnp": 1}, 0, 0, 0),
        ({"medtrnt": 1, "medtroc": 1, "medtroth": 1}, 0, 0, 0),
    ],
    ids=["waiting list", "no appointment", "both waiting items", "not available nearby",
         "cost only", "patient-side and other"],
)
def test_waiting_geographic_and_supply_barriers(tmp_path, reasons, waiting, geographic, supply):
    dataset = build(tmp_path, ess11=[unmet(**reasons)])

    row = only(dataset, 2023)
    assert (row["waiting_barrier"], row["geographic_barrier"], row["supply_barrier"]) == (
        waiting, geographic, supply)


@pytest.mark.parametrize("flag", ["medtrref", "medtrdk", "medtrna"])
def test_unmet_need_without_substantive_reason_has_every_barrier_missing(tmp_path, flag):
    dataset = build(tmp_path, ess7=[unmet(**{flag: 1})])

    row = only(dataset, 2014)
    assert row["unmet_healthcare_need"] == 1
    for barrier in BARRIERS:
        assert is_missing(row[barrier]), barrier


def test_reason_marked_without_unmet_need_answer_is_ignored(tmp_path):
    # One real ESS7 record: medtrun = 9 (no answer) with medtrnaa marked.
    dataset = build(tmp_path, ess7=[respondent(medtrun=9, medtrnaa=1, medtrnap=0)])

    row = only(dataset, 2014)
    assert is_missing(row["unmet_healthcare_need"])
    assert is_missing(row["waiting_barrier"])


SINGLE_ITEMS = {
    "time_off_work": "medtrnt", "other_commitments": "medtroc", "waiting_list": "medtrwl",
    "no_appointment": "medtrnaa", "other_reason": "medtroth",
}


@pytest.mark.parametrize(("column", "item"), SINGLE_ITEMS.items())
def test_single_item_flags_follow_the_barrier_rule(tmp_path, column, item):
    dataset = build(tmp_path, ess7=[
        unmet(idno=1, **{item: 1}),
        unmet(idno=2, medtrnp=1),
        respondent(idno=3),
        respondent(idno=4, medtrun=8),
        unmet(idno=5, medtrdk=1),
    ])

    values = [only(dataset, 2014, idno=i)[column] for i in range(1, 6)]
    assert values[:3] == [1, 0, 0]
    assert is_missing(values[3]) and is_missing(values[4])


def test_did_not_need_care_is_read_only_among_respondents_without_unmet_need(tmp_path):
    dataset = build(tmp_path, ess11=[
        respondent(idno=1, medtrnu=2),  # did not need care
        respondent(idno=2, medtrnu=1),  # was able to get the care needed
        unmet(idno=3, medtrnp=1, medtrnu=1),  # one of the inconsistent ESS11 records
        respondent(idno=4, medtrun=8, medtrnu=2),  # asked E16 after "don't know"
        respondent(idno=5, medtrnu=8),
    ])

    values = [only(dataset, 2023, idno=i)["did_not_need_care"] for i in range(1, 6)]
    assert values[:2] == [1, 0]
    assert all(is_missing(v) for v in values[2:])


def test_only_ess19_countries_remain_with_wave_weights_and_design(tmp_path):
    dataset = build(
        tmp_path,
        ess7=[respondent("FR", 1), respondent("CZ", 2), respondent("DK", 3)],
        ess11=[respondent("NO", 1), respondent("IT", 2), respondent("BG", 3)],
    )

    assert sorted(zip(dataset["wave"], dataset["cntry"])) == [(2014, "FR"), (2023, "NO")]
    for column in ["anweight", "pspwght", "pweight", "dweight", "psu", "stratum"]:
        assert dataset[column].notna().all(), column
    assert only(dataset, 2023, "NO")["psu"] == 201
    assert only(dataset, 2023, "NO")["anweight"] == pytest.approx(0.55)


def test_ess7_design_variables_come_from_the_sddf_by_country_and_respondent(tmp_path):
    # Same idno in two countries, and the SDDF rows in another order.
    ess7 = [respondent("FR", 1), respondent("FR", 2), respondent("DE", 1)]
    sddf = [
        {"cntry": "DE", "idno": 1, "psu": 9001, "stratum": 901},
        {"cntry": "FR", "idno": 2, "psu": 5002, "stratum": 502},
        {"cntry": "FR", "idno": 1, "psu": 5001, "stratum": 501},
        {"cntry": "CZ", "idno": 1, "psu": 7001, "stratum": 701},
    ]
    dataset = build(tmp_path, ess7=ess7, sddf=sddf)

    design = {(r.cntry, r.idno): (r.psu, r.stratum) for r in dataset[dataset["wave"] == 2014].itertuples()}
    assert design == {("FR", 1): (5001, 501), ("FR", 2): (5002, 502), ("DE", 1): (9001, 901)}


def test_country_without_design_information_is_flagged(tmp_path):
    ess7 = [respondent("FR", 1), respondent("DE", 1)]
    sddf = [{"cntry": "FR", "idno": 1, "psu": 5001, "stratum": 501}]
    dataset = build(tmp_path, ess7=ess7, sddf=sddf,
                    ess11=[respondent("FR", 1), respondent("DE", 1, psu=float("nan"))])

    flags = {(r.wave, r.cntry): r.design_info_missing for r in dataset.itertuples()}
    assert flags == {(2014, "FR"): False, (2014, "DE"): True,
                     (2023, "FR"): False, (2023, "DE"): True}
    assert is_missing(only(dataset, 2014, "DE")["psu"])


def test_collection_mode_per_country_and_wave_and_mode_change_flag(tmp_path):
    countries = ["FR", "ES", "AT"]
    dataset = build(
        tmp_path,
        ess7=[respondent(c, i) for i, c in enumerate(countries, 1)],
        ess11=[respondent(c, i) for i, c in enumerate(countries, 1)],
    )

    modes = {(r.wave, r.cntry): (r.collection_mode, r.mode_changed) for r in dataset.itertuples()}
    assert modes == {
        (2014, "FR"): ("face to face (CAPI)", True),
        (2023, "FR"): ("face to face + video", True),
        # Paper to computer: same mode, other instrument (facts note, point 3).
        (2014, "ES"): ("face to face (PAPI)", False),
        (2023, "ES"): ("face to face", False),
        (2014, "AT"): ("face to face (CAPI)", False),
        (2023, "AT"): ("face to face", False),
    }


def test_video_interviews_are_flagged_per_respondent(tmp_path):
    dataset = build(tmp_path, ess11=[respondent(idno=1, mode=1), respondent(idno=2, mode=2),
                                     respondent(idno=3, mode=9)])

    assert only(dataset, 2014)["video_interview"] == 0
    assert [only(dataset, 2023, idno=i)["video_interview"] for i in (1, 2)] == [0, 1]
    assert is_missing(only(dataset, 2023, idno=3)["video_interview"])


@pytest.mark.parametrize("declare_missing", [True, False], ids=["declared", "undeclared"])
@pytest.mark.parametrize(
    ("variable", "code"),
    [("health", 8), ("hlthhmp", 7), ("hinctnta", 77), ("hincfel", 9), ("eisced", 99),
     ("eisced", 55), ("eisced", 0), ("mnactic", 66), ("agea", 999), ("gndr", 9),
     ("domicil", 8), ("brncntr", 7)],
)
def test_covariate_missing_codes_become_missing(tmp_path, variable, code, declare_missing):
    dataset = build(tmp_path, ess7=[respondent(idno=1, **{variable: code}), respondent(idno=2)],
                    declare_missing=declare_missing)

    assert is_missing(only(dataset, 2014, idno=1)[variable])
    assert only(dataset, 2014, idno=2)[variable] == respondent()[variable]


@pytest.mark.parametrize("flag", ["dshltref", "dshltdk", "dshltna"])
def test_daily_activity_items_are_missing_when_the_question_was_not_answered(tmp_path, flag):
    dataset = build(tmp_path, ess11=[respondent(idno=1, **{flag: 1}), respondent(idno=2, dshltgp=1)])

    unanswered = only(dataset, 2023, idno=1)
    assert is_missing(unanswered["dshltgp"]) and is_missing(unanswered["dshltms"])
    answered = only(dataset, 2023, idno=2)
    assert (answered["dshltgp"], answered["dshltms"]) == (1, 0)


def test_count_table_counts_respondents_unmet_need_and_barriers_by_country_and_wave(tmp_path):
    dataset = build(
        tmp_path,
        ess7=[
            unmet("FR", 1, medtrnp=1, medtrwl=1),
            unmet("FR", 2, medtrnaa=1),
            unmet("FR", 3, medtrnl=1, medtrnt=1),
            unmet("FR", 4, medtrref=1),
            respondent("FR", 5),
            respondent("FR", 6, medtrun=8),
            respondent("DE", 1),
        ],
        ess11=[unmet("FR", 1, medtrnp=1), respondent("FR", 2)],
    )

    table = count_table(dataset).set_index(["cntry", "wave"])

    fr_2014 = table.loc[("FR", 2014)]
    assert fr_2014.to_dict() == {
        "respondents": 6,
        "unmet_healthcare_need_missing": 1,
        "unmet_healthcare_need": 4,
        "barriers_unknown": 1,
        "cost_barrier": 1,
        "waiting_barrier": 2,
        "geographic_barrier": 1,
        "supply_barrier": 3,
        "time_off_work": 1,
        "other_commitments": 0,
        "waiting_list": 1,
        "no_appointment": 1,
        "other_reason": 0,
    }
    assert table.loc[("DE", 2014), "respondents"] == 1
    assert table.loc[("DE", 2014), "unmet_healthcare_need"] == 0
    assert table.loc[("FR", 2023), "cost_barrier"] == 1
    assert table.loc[("ESS-19", 2014), "respondents"] == 7
    assert table.loc[("ESS-19", 2014), "supply_barrier"] == 3
    assert table.loc[("ESS-19", 2023), "respondents"] == 2


def test_analysis_dataset_is_written_to_the_processed_folder_and_reads_back(tmp_path):
    dataset = build(tmp_path, ess7=[unmet(medtrnp=1), respondent(idno=2, medtrun=8)])

    path = write_analysis_dataset(dataset, tmp_path / "processed")

    assert path.parent == tmp_path / "processed"
    pd.testing.assert_frame_equal(pd.read_parquet(path), dataset)


def test_income_not_available_is_distinct_from_income_not_declared(tmp_path):
    # Estonia ESS7: the ESS omitted hinctnta for the whole country (system-missing).
    dataset = build(tmp_path, ess7=[
        respondent("EE", 1, hinctnta=float("nan")), respondent("EE", 2, hinctnta=float("nan")),
        respondent("FR", 1, hinctnta=77), respondent("FR", 2),
    ])

    flags = {(r.cntry, r.idno): r.income_not_available for r in dataset[dataset["wave"] == 2014].itertuples()}
    assert flags == {("EE", 1): True, ("EE", 2): True, ("FR", 1): False, ("FR", 2): False}
    assert all(is_missing(only(dataset, 2014, c, 1)["hinctnta"]) for c in ("EE", "FR"))
