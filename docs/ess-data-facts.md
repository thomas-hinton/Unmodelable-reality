# ESS data facts: missing codes, wording, collection mode, editions

Reference note for the preparation step and the report. It settles the facts that spec #2 left "to verify", from the documentation downloaded into `data/raw/*/docs/` and from the `.sav` files themselves. Vocabulary follows [`GLOSSARY.md`](../GLOSSARY.md).

All counts below are on the **ESS-19 only** (ESS7: 36,535 respondents; ESS11: 30,638 respondents), unweighted.

## Sources and how to cite them

Short names used in this note. **Page numbers are PDF page numbers** (the page the PDF viewer shows), not the number printed on the page; for the ESS11 codebook the printed number is one lower.

| Short name | Document | File in `data/raw/` |
|---|---|---|
| Q7 | ESS7 source main questionnaire | `ess7/docs/ESS7_source_main_questionnaire.pdf` |
| Q11 | ESS11 source questionnaires | `ess11/docs/ESS11_Source_Questionnaires.pdf` |
| CB7 | ESS7 Appendix A7 Codebook, edition 1.0 (01.12.18) | `ess7/docs/ESS7_appendix_a7_e01_0.pdf` |
| CB11 | ESS11 Appendix A7 Codebook, edition 4.1 | `ess11/docs/ESS11_appendix_a7_e04_1.pdf` |
| DDR7 | ESS7-2014 Documentation Report, edition 3.2 | `ess7/docs/ESS7_data_documentation_report_e03_2.pdf` |
| CDR11 | ESS11-2023 Country Documentation Report, edition 4.0 (19.11.25) | `ess11/docs/ESS11_country_documentation_report_e04.pdf` |
| WG | Kaminska, *Guide to Using Weights and Sample Design Indicators with ESS Data*, V1.2, 6 July 2023 | `ess*/docs/ESS_weighting_data_1_2.pdf` |
| SAV7, SAV11, SDDF7 | The data files themselves (value labels, declared SPSS missing values, observed values) | `ess7/data/ESS7e02_3.sav`, `ess11/data/ESS11e04_2.sav`, `ess7/sddf/ESS7SDDFe1_2.sav` |

"Checked in SAV" means: read with `pyreadstat` and `user_missing=True`, so that the raw codes are kept.

## 1. Missing-value codes

### How to read the files

- In both `.sav` files the missing codes below are **declared as SPSS user-missing values**. `pyreadstat.read_sav()` with its default `user_missing=False` already turns them into `NaN`, which is what preparation wants. With `user_missing=True` the raw codes (7, 77, 999 …) come back as numbers and must be recoded by hand.
- Codes 6 / 66 ("Not applicable") are declared missing too: the default read turns them into `NaN` as well (relevant for `medtrnu` and `mainact`).
- **Multiple-choice items have no missing code at all.** Each answer is a separate 0/1 variable ("Not marked" / "Marked"), and a respondent who was not asked the question, or who refused it, gets 0 on every item. The real missing information sits in companion items (`…ref`, `…dk`, `…na`, `…nap`). A raw 0 on these items is therefore **not** a "no". See the rules for `medtr*` and `dshlt*` below.
- Some missing values are plain system-missing (`NaN` in the file), not a code: Estonia's `hinctnta` in ESS7 (see point 7).

### Table for the preparation step

Codes and labels are **identical in ESS7 and ESS11** for every variable (SAV7, SAV11; CB7 and CB11 pages given). "Observed" counts are ESS-19 respondents carrying each missing code, ESS7 / ESS11.

| Variable | Valid values | Missing codes (both waves) | Observed missing, ESS7 / ESS11 | Codebook |
|---|---|---|---|---|
| `medtrun` | 1 Yes, 2 No | 7 Refusal, 8 Don't know, 9 No answer | 260 / 162 | CB7 p. 252; CB11 p. 180 |
| `medtrnp`, `medtrnt`, `medtroc`, `medtrnl`, `medtrwl`, `medtrnaa`, `medtroth` | 0 Not marked, 1 Marked | none in the item; use `medtrun` and `medtrref`/`medtrdk`/`medtrna` (rule below) | — | CB7 pp. 252–256; CB11 pp. 180–182 |
| `medtrnap`, `medtrref`, `medtrdk`, `medtrna` | 0 Not marked, 1 Marked | flags, not answers | — | CB7 pp. 256–258; CB11 pp. 182–183 |
| `medtrnu` | 1 Were able to get care needed, 2 Did not need care | 6 Not applicable, 7 Refusal, 8 Don't know, 9 No answer | 6 for those not asked E16 / D16: `medtrun` = 1 in both waves, plus `medtrun` = 7 or 9 in ESS11 (6 ESS11 records with `medtrun` = 1 carry 1 instead); ESS7 refusals were asked and carry 7, 1, 2 or 8 | CB7 p. 258; CB11 p. 183 |
| `health` | 1 Very good … 5 Very bad | 7, 8, 9 | 43 / 38 | CB7 p. 92; CB11 p. 72 |
| `hlthhmp` | 1 Yes a lot, 2 Yes to some extent, 3 No | 7, 8, 9 | 78 / 81 | CB7 p. 93; CB11 p. 73 |
| `dshltgp`, `dshltms` | 0 Not marked, 1 Marked | none in the item; missing when `dshltref`, `dshltdk` or `dshltna` = 1 | ref/dk/na marked: 89 / 80 | CB7 pp. 249–251; CB11 pp. 178–179 |
| `hinctnta` | 1–10 (deciles, letters J R C M F S K P D H) | 77 Refusal, 88 Don't know, 99 No answer; **plus system-missing for Estonia ESS7** | 5,475 + 2,051 EE / 5,143 | CB7 p. 427; CB11 p. 307 |
| `hincfel` | 1 Living comfortably … 4 Very difficult | 7, 8, 9 | 306 / 282 | CB7 p. 428; CB11 p. 308 |
| `eisced` | 1–7 (ES-ISCED I … V2) | 77, 88, 99; also 0 "Not possible to harmonise" and 55 "Other" (not missing codes, but not a level: set to missing, see point 9) | 121 (+123 "Other") / 103 (+148 "Other") | CB7 p. 341; CB11 p. 241 |
| `mainact` | 1–9 | 66 Not applicable, 77, 88, 99 | **31,711 / 27,013 (87 % / 88 %)**, see note | CB7 p. 386; CB11 p. 278 |
| `mnactic` (proposed instead of `mainact`) | 1–9, same categories | 66, 77, 88, 99 | 116 / 118 | CB7 p. 387; CB11 p. 278 |
| `agea` | 14–114 (ESS7), 15–90 (ESS11) | 999 Not available | 89 / 205 | CB7 p. 315; CB11 p. 222 |
| `gndr` | 1 Male, 2 Female | 9 No answer | 0 / 0 | CB7 p. 309; CB11 p. 219 |
| `domicil` | 1 Big city … 5 Farm or home in countryside | 7, 8, 9 | 35 / 59 | CB7 p. 341; CB11 p. 238 |
| `region` | NUTS codes, as strings | `"99999"` | 3 (GB) / 0 | CB7 p. 611; CB11 p. 466 |
| `brncntr` | 1 Yes, 2 No | 7, 8, 9 | 8 / 17 | CB7 p. 148; CB11 p. 108 |

### Rule for the Unmet healthcare need and the Barriers

Derived from the routing (point 2) and checked in SAV7 and SAV11:

| `medtrun` | Unmet healthcare need | Each Barrier item (`medtrnp`, `medtrwl`, …) |
|---|---|---|
| 1 Yes, at least one of the seven substantive reasons marked | 1 | the item's 0/1 |
| 1 Yes, no substantive reason marked (only `medtrref`, `medtrdk` or `medtrna` marked): 66 / 65 respondents | 1 | missing (reason unknown) |
| 2 No | 0 | 0 |
| 7, 8, 9 | missing | missing (**the file says 0**: do not use it) |

The trap: respondents with `medtrun` = 7/8/9 have 0 ("Not marked") on every reason item in the file, because they were never asked. Taking the items at face value would turn 260 / 162 unknowns into "no Barrier".

Card codes → Barriers (spec #2, user stories 8 and 22):

| Card code | Item | Barrier |
|---|---|---|
| 01 Could not pay for it | `medtrnp` | Cost barrier |
| 05 The waiting list was too long | `medtrwl` | Waiting barrier (`medtrwl` OR `medtrnaa`) |
| 06 There were no appointments available | `medtrnaa` | Waiting barrier |
| 04 Not available where you live or nearby | `medtrnl` | Geographic barrier |
| 05, 06, 04 | `medtrwl`, `medtrnaa`, `medtrnl` | Supply barrier (Waiting OR Geographic) |
| 02 Could not take the time off work, 03 Had other commitments | `medtrnt`, `medtroc` | patient-side items, no glossary Barrier |
| 07 Other | `medtroth` | other |

### Notes on single variables

- **`mainact` is filtered.** It is asked only "if more than one coded at F17a" (CB11 p. 278; CB7 p. 386), i.e. to respondents who ticked several activities, so 87–88 % are "Not applicable". The ESS variable for everyone's main activity is **`mnactic`** ("Main activity, last 7 days. All respondents. Post coded", CB7 p. 387; CB11 p. 278), with the same categories. Raised on #2.
- **`agea`.** ESS11 ages are top-coded at 90 for anonymisation in all countries (CB11 p. 222: "Variable has been subject to anonymisation"; 178 ESS-19 respondents are at 90). ESS7 is not top-coded (maximum 114). Use an open top age group (e.g. 75+), which makes this harmless. Two Dutch ESS7 respondents are aged 14; they are in the ESS sample and should be kept.
- **`dshltgp` / `dshltms`** come from a "code all that apply" question (Q7 E13 p. 34; Q11 D13 p. 38). "None of these" is `dshltnt`; missing is signalled by `dshltref`, `dshltdk`, `dshltna`.
- **`region`.** The NUTS level is chosen by each country and sometimes changes between rounds (e.g. Sweden: NUTS 3 in ESS7, NUTS 2 in ESS11; DDR7 item 40 and CDR11 "NUTS level used for the regional variable" in each country report). Israel has a single region code in both waves. Regions are therefore not harmonised across waves; **decision: `region` is not used in the analysis** (see the last section).

## 2. The filter and the reasons question

### Wording

ESS7 (Q7 pp. 34–35, questions E14–E16, CARD 49) and ESS11 (Q11 p. 39, questions D14–D16, CARD 41):

> **E14 / D14.** In the last 12 months, that is since [MONTH, YEAR], were you ever unable to get a medical consultation or the treatment you needed for any of the reasons listed on this card?
>
> **E15 / D15.** *(Ask if code 1 at E14 / D14, still the same card.)* Which of the reasons on the card explains why you were unable to get this medical consultation or treatment? CODE ALL THAT APPLY. INTERVIEWER PROBE: 'Any others'?
>
> Card: 01 Could not pay for it · 02 Could not take the time off work · 03 Had other commitments · 04 The treatment you needed was not available where you live or nearby · 05 The waiting list was too long · 06 There were no appointments available · 07 Other (WRITE IN)
>
> **E16 / D16.** *(Ask if code 2 or 8 at E14 / D14.)* Was that because… you were able to get any medical consultation or treatment you needed, or, you did not need a medical consultation or treatment in the last 12 months?

**The question stem, the card and the seven reasons are word-for-word identical in ESS7 and ESS11.** The only differences are presentational:

- question numbers and card numbers (E14–E16 / CARD 49 in ESS7; D14–D16 / CARD 41 in ESS11);
- ESS7 prints an interviewer note on how to fill in [MONTH, YEAR]; the ESS11 source questionnaire drops it (the ESS11 codebook still repeats it, CB11 p. 180);
- ESS11 prints an explicit "(Refusal) 7" code at D14 that routes to D17, skipping D16; ESS7 prints only "(Don't know) 8". Both files contain refusals, so this changes nothing for the Unmet healthcare need.

The CB11 entries for the reasons still say "ASK IF CODE 1 AT E14 / STILL CARD 49" (pp. 180–183): copied from ESS7. The source questionnaire (Q11) is the authority.

### Who answers the reasons

Only respondents with `medtrun` = 1 ("Yes") are routed to the reasons (Q7 p. 35; Q11 p. 39; CB7 p. 253 "Filter: If code 1 at E14"). Checked in SAV: no respondent with `medtrun` ≠ 1 has a substantive reason marked, in either wave, with one exception (an ESS7 respondent with `medtrun` = 9 and `medtrnaa` marked; the rule below sets it to missing). `medtrnap` ("not applicable") is marked for every non-routed respondent with `medtrun` = 2, 7 or 8.

### How the reasons are coded

Each reason is its own 0/1 variable (0 Not marked, 1 Marked), plus `medtrnap`, `medtrref`, `medtrdk`, `medtrna`. Non-routed respondents are coded **0 on every reason item**, not missing (SAV7, SAV11). Several reasons can be marked: among respondents with an Unmet healthcare need, 22 % mark two or more in each wave.

| | ESS7 | ESS11 |
|---|---|---|
| Respondents with `medtrun` = 1 | 4,602 | 5,025 |
| … with no substantive reason marked | 66 | 65 |
| … with one / two / three or more reasons | 3,539 / 698 / 299 | 3,844 / 864 / 252 |

### `medtroth` and `medtrnu`

Both exist in both waves (SAV7, SAV11; CB7 pp. 256, 258; CB11 pp. 182, 183).

- `medtroth` is the "Other" reason (card code 07), a Barrier item like the others.
- `medtrnu` is **not** a reason and **not** "don't know": it is question E16 / D16, asked to those who answered `medtrun` = 2 or 8 (in ESS7, refusals were asked too), and says whether they were able to get the care they needed (1) or did not need any (2). It is coded 6 "Not applicable" for respondents with `medtrun` = 1 (6 inconsistent ESS11 records carry 1). Use `medtrnu` only when `medtrun` = 2. The "don't know" reason is `medtrdk`. Spec #2 (user story 8) groups `medtroth` and `medtrnu` as "other / don't know"; raised on #2.
- `medtrnu` is useful as is: it separates people who had no Healthcare need from people whose need was met, among those without an Unmet healthcare need.

## 3. Data-collection mode by country and wave

Sources: DDR7 item 37 "Mode of data collection" (country report, page given); CDR11 "Mode of data collection" (country report, page given); the ESS11 `mode` variable (SAV11; CB11 p. 551: 1 face to face CAPI, 2 video, 3 web self-completion, 4 paper self-completion, 9 not available). ESS7 has no `mode` variable.

**ESS7: every ESS-19 country interviewed face to face.** 15 countries used CAPI and four used paper-and-pencil (PAPI): Spain, Israel, Lithuania and Poland.

**ESS11: interviewer-administered in every ESS-19 country**, face to face, with **video interviews (Microsoft Teams) added in seven countries**. No ESS-19 country used self-completion (web or paper) for the main questionnaire. The CDR11 interview counts do not always match the data file (Finland: 1,564 face to face + 344 video in CDR11, 1,563 records in the file), so the shares below come from `mode` in SAV11.

| Country | ESS7 mode (DDR7) | ESS11 mode (CDR11) | ESS11 video interviews in SAV11 | Mode changed? |
|---|---|---|---|---|
| AT | Face to face, CAPI (p. 21) | Face to face (p. 8) | 1 of 2,354 | no |
| BE | Face to face, CAPI (p. 28) | Face to face (p. 16) | 3 of 1,594 | no |
| CH | Face to face, CAPI (p. 156) | Face to face + video (p. 264) | 57 of 1,384 (4.1 %) | **yes** |
| DE | Face to face, CAPI (p. 70) | Face to face (p. 80) | 0 of 2,420 | no |
| EE | Face to face, CAPI (p. 49) | Face to face (p. 52) | 0 of 1,293 | no |
| ES | Face to face, **PAPI** (p. 142) | Face to face (p. 244) | 0 of 1,844 | paper → computer only |
| FI | Face to face, CAPI (p. 56) | Face to face + video (p. 62) | 419 of 1,563 (26.8 %) | **yes** |
| FR | Face to face, CAPI (p. 63) | Face to face + video (p. 71) | 72 of 1,771 (4.1 %) | **yes** |
| GB | Face to face, CAPI (p. 164) | Face to face + video (p. 285) | 44 of 1,684 (2.6 %) | **yes** |
| HU | Face to face, CAPI (p. 78) | Face to face (p. 98) | 1 of 2,118 | no |
| IE | Face to face, CAPI (p. 85) | Face to face (p. 127) | 0 of 2,017 | no |
| IL | Face to face, **PAPI** (p. 92) | Face to face (p. 136) | 0 of 906 | paper → computer only |
| LT | Face to face, **PAPI** (p. 99) | Face to face (p. 156) | 2 of 1,365 | paper → computer only |
| NL | Face to face, CAPI (p. 106) | Face to face + video (p. 174) | 78 of 1,695 (4.6 %) | **yes** |
| NO | Face to face, CAPI (p. 113) | Face to face + video (p. 185) | 647 of 1,337 (48.4 %) | **yes** |
| PL | Face to face, **PAPI** (p. 120) | Face to face (p. 195) | 0 of 1,442 | paper → computer only |
| PT | Face to face, CAPI (p. 128) | Face to face (p. 206) | 0 of 1,373 | no |
| SE | Face to face, CAPI (p. 149) | Face to face + video (p. 254) | 147 of 1,230 (12.0 %) | **yes** |
| SI | Face to face, CAPI (p. 135) | Face to face (p. 235) | 0 of 1,248 | no |

### Countries whose mode changed between 2014 and 2023

**CH, FI, FR, GB, NL, NO, SE**: video interviews were added in ESS11 to a design that was face to face only in ESS7.

Not counted as a mode change: ES, IL, LT and PL moved from paper to computer-assisted face-to-face interviewing. The interviewer still reads the questions in person, so this changes the instrument, not the mode. The report should say so in one line.

France is in the list, with 4 % video interviews. A robustness check that drops every listed country would drop the country the study is about. Decided instead (raised and settled on #2):

1. main robustness check: drop the **video interviews themselves** (`mode` = 2 in ESS11), which keeps every country and is possible because ESS11 records the mode for each respondent;
2. country-level check: drop the countries where video interviews are a sizeable share, **NO (48 %), FI (27 %) and SE (12 %)** (threshold: 10 %).

Implementation note (issue #13): in check 1 the video interviews are not deleted from the data but set out of every base (their indicators set to missing), so that the face-to-face respondents are a domain of the whole sample. Deleting the rows leaves some Finnish ESS11 strata with a single psu, which Taylor linearisation cannot handle. The estimates are the same; only the variance keeps every psu.

## 4. Fieldwork periods

ESS7 dates from DDR7 item 39; ESS11 dates from CDR11 ("Start / End date of main data collection"). The interview dates in SAV7 (`inwyys`, `inwmms`) and SAV11 (`inwds`) agree with them.

| Country | ESS7 fieldwork | ESS11 fieldwork |
|---|---|---|
| AT | 14.10.2014 – 05.05.2015 | 13.06.2023 – 03.12.2023 |
| BE | 10.09.2014 – 01.02.2015 | 28.06.2023 – 11.02.2024 |
| CH | 29.08.2014 – 20.02.2015 | 09.03.2023 – 31.01.2024 |
| DE | 18.08.2014 – 05.02.2015 | 09.05.2023 – 21.12.2023 |
| EE | 07.09.2014 – 29.12.2014 | **16.09.2024 – 01.12.2024** |
| ES | **22.01.2015 – 25.06.2015** | **08.02.2024 – 01.06.2024** |
| FI | 03.09.2014 – 09.02.2015 | 01.08.2023 – 30.01.2024 |
| FR | 31.10.2014 – 03.03.2015 | 23.08.2023 – 04.02.2024 |
| GB | 01.09.2014 – 25.02.2015 and 02.10.2015 – 07.12.2015 | 03.07.2023 – 09.12.2023 |
| HU | **24.04.2015 – 26.06.2015** | 05.05.2023 – 10.11.2023 |
| IE | 04.09.2014 – 31.01.2015 | 27.06.2023 – 03.01.2024 |
| IL | **12.05.2015 – 13.12.2015** | 06.12.2023 – 03.11.2024 (see note) |
| LT | **11.04.2015 – 14.06.2015** | 04.09.2023 – 31.12.2023 |
| NL | 08.09.2014 – 15.01.2015 | 31.03.2023 – 07.11.2023 |
| NO | 20.08.2014 – 08.01.2015 | 17.04.2023 – 30.11.2023 |
| PL | **17.04.2015 – 14.09.2015** | 21.10.2023 – 26.03.2024 |
| PT | **02.02.2015 – 30.11.2015** | 25.09.2023 – 29.02.2024 |
| SE | 01.08.2014 – 30.01.2015 | 08.03.2023 – 08.12.2023 |
| SI | 09.10.2014 – 01.02.2015 | 21.03.2023 – 14.08.2023 |

Bold: fieldwork entirely in the year after the round's nominal year. "ESS7 = 2014" and "ESS11 = 2023" are round labels. Six ESS7 countries interviewed only in 2015, and Estonia's ESS11 fieldwork is entirely in autumn 2024. Because `medtrun` asks about "the last 12 months", the period covered runs from about August 2013 to December 2015 for ESS7, and from about March 2022 to December 2024 for ESS11.

Note on Israel: CDR11 prints "2023-06-12" and "2024-03-11" (p. 135). The SAV11 interview dates run from 6 December 2023 to 30 October 2024, so these are year-day-month dates: 6 December 2023 to 3 November 2024.

## 5. Weights

- **Definition.** `anweight` = `pspwght` × `pweight` (WG §4.2 p. 7 and Box 1–3 p. 8). `pspwght` is the design weight with post-stratification on gender, age, education and region (WG p. 4–5); `pweight` corrects for country population size (CB11 p. 5).
- **Checked in SAV.** On the ESS-19, `anweight` equals `pspwght * pweight` to within 5 × 10⁻⁷ in ESS7 (rounding) and exactly in ESS11. No weight is missing in either file. WG says `anweight` is only provided from round 9 on (p. 6); ESS7 edition 2.3 includes it anyway (see README), with the same value as the formula.
- **Recommended use.** WG p. 6: "by default you should always use anweight (analysis weight) as a weight in all analysis", single-country analysis included; `pspwght` "can be used for single country analysis or for cross-country comparisons and … should give you the same estimates as anweight". `dweight` alone is not recommended (p. 6). WG p. 5 and p. 14: always take account of the weights, clustering and stratification. Leaving stratification out makes the standard errors conservative (p. 5).
- Spec #2's rule (`anweight` for pooled and cross-country estimates, `pspwght` within one country) gives the same estimates as WG's default. It contradicts nothing.

## 6. Design variables

| | Where `psu` and `stratum` are | Join key | ESS-19 countries without design information |
|---|---|---|---|
| ESS7 | SDDF edition 1.2 (`ESS7SDDFe1_2.sav`), not in the main file (WG §4.1 p. 7: "For rounds 7 and 8, the sample design indicators are in the integrated SDDF") | `cntry` + `idno` | none |
| ESS11 | main integrated file (WG §4.1 p. 7: "From round 9 onwards … already included in the integrated … data file"; CB11 pp. 551–552) | — | none |

Checked in SAV:

- ESS7: all 36,535 ESS-19 respondents match exactly one SDDF row on `cntry` + `idno`; no `psu` or `stratum` is missing.
- ESS11: no `psu` or `stratum` is missing for the ESS-19.
- In both waves each `psu` and `stratum` value belongs to one country only, so the codes can be used as they are in pooled analysis (WG §4.1 warns that this is not the case for rounds 1–6).
- No stratum has a single PSU, so Taylor linearisation needs no special handling.
- Some countries use an unclustered design (one PSU per respondent): CH, EE, FI, NL and SE in ESS7; CH, EE, FI, IL, NL, NO and SE in ESS11. NL and SE have a single stratum in ESS7.

**The fallback (standard errors clustered by country) is not needed for any ESS-19 country in either wave.**

## 7. Income (`hinctnta`)

- **Definition.** Household's total net income from all sources, after tax and compulsory deductions, read off a showcard with ten letter-coded bands (Q7 F41 p. 53; Q11 F41 p. 73). The bands are **national**: "ten income range categories, each corresponding broadly to DECILES OF THE ACTUAL HOUSEHOLD INCOME RANGE in your country" (note on framing the decile income question, Q7 p. 54; Q11 p. 73, wording identical in both waves). Each country sets its bands from national sources following the ESS Data Protocol of the round. The country-by-country bands are in Appendix A2 *Income*, not downloaded and not needed for the analysis.
- The bands are **approximate** deciles, set before fieldwork, so the sample is not spread 10 % per decile (e.g. ESS11, ESS-19: 1,722 respondents in decile 1 against 2,899 in decile 7). Quintiles derived from them (1–2, 3–4, 5–6, 7–8, 9–10) are relative positions in the national distribution. They are comparable across countries as ranks, not as amounts.
- **Estonia, ESS7: no income data.** "F41 (HINCTNTA): The income categories used in the questionnaire does not represent the Estonian income deciles. The data from the variable has been omitted from the integrated data file" (DDR7 Estonia, item 46, p. 53; CB7 p. 428). All 2,051 Estonian ESS7 respondents are system-missing. This is a documentation decision, not respondent non-response. Raised on #2.
- **Germany, ESS7:** the showcard had an error in the ninth decile of the annual amounts ("49.921 bis 59.520" instead of "46.921 bis 59.520"; DDR7 Germany, item 46, p. 74; CB7 p. 428). Minor; one line in the annex.
- **Income non-response** (codes 77/88/99) is highest in Israel ESS11 (49 %), then PL, GB, HU, IE, PT (23–29 %) in ESS11. It is lowest in the Nordic countries (4–6 %). France: 6 % (ESS7), 11 % (ESS11).
- `hincfel` (subjective income) has no such gap: Estonia ESS7 has it, so it is the fallback for the income gradient in Estonia 2014.

## 8. `domicil` and the urban/rural split

`domicil` is the **respondent's own description** of the area where they live: "Which phrase on this card best describes the area where you live?" (CB11 p. 238; CB7 p. 341). Categories, identical in both waves: 1 A big city, 2 Suburbs or outskirts of big city, 3 Town or small city, 4 Country village, 5 Farm or home in countryside.

Proposed split, unchanged: **rural = 4 + 5**, **urban = 1 + 2 + 3**. The documentation gives no official urban/rural grouping and nothing against this one. Two cautions for the report:

- the measure is subjective, and what counts as a "village" differs by country: the rural share ranges from 12 % (IL ESS11) to 58 % (CH), so H3 needs country fixed effects, as spec #2 already plans;
- for Germany, CB11 (p. 238) notes that ESS11 `domicil` was subject to anonymisation; all five categories are still present in the German data.

## 9. `eisced` and the three education levels

`eisced` is the European survey version of ISCED, recoded by the ESS from the harmonised `edulvlb` (CB11 p. 241; CB7 p. 341). Categories, identical in both waves:

| Code | Label | Proposed level |
|---|---|---|
| 1 | ES-ISCED I, less than lower secondary | **low** |
| 2 | ES-ISCED II, lower secondary | **low** |
| 3 | ES-ISCED IIIb, lower tier upper secondary | **medium** |
| 4 | ES-ISCED IIIa, upper tier upper secondary | **medium** |
| 5 | ES-ISCED IV, advanced vocational, sub-degree | **medium** |
| 6 | ES-ISCED V1, lower tertiary education, BA level | **high** |
| 7 | ES-ISCED V2, higher tertiary education, ≥ MA level | **high** |
| 0 | Not possible to harmonise into ES-ISCED | missing (no ESS-19 respondent) |
| 55 | Other | missing (123 / 148 respondents) |
| 77, 88, 99 | Refusal, Don't know, No answer | missing |

Low = below upper secondary; medium = upper secondary and post-secondary non-tertiary; high = tertiary. This is the usual three-level grouping of ISCED. The underlying national education questions changed between rounds in some countries: AT, DE, ES and NL in ESS7 (DDR7 item 46, pp. 25, 74, 146, 110), and DE, PL and PT in ESS11 (CB11 p. 241). The harmonised code is built to absorb such changes; one line in the annex is enough.

## 10. Editions and DOIs

Checked against the `edition` and `proddate` variables inside each file and the DOI printed in the HTML codebooks shipped with the downloads.

| Data set | Edition | Production date (in file) | DOI |
|---|---|---|---|
| ESS7 integrated file | 2.3 | 23.11.2023 | [10.21338/ess7e02_3](https://doi.org/10.21338/ess7e02_3) |
| ESS7 sample data (SDDF) | 1.2 | 20.09.2019 | [10.21338/ess7sddfe1_2](https://doi.org/10.21338/ess7sddfe1_2) |
| ESS11 integrated file | 4.2 | 02.07.2026 | [10.21338/ess11e04_2](https://doi.org/10.21338/ess11e04_2) |

Full citations (as given by the ESS Data Portal; they are already in `report/references.bib`):

- European Social Survey European Research Infrastructure (ESS ERIC). (2023). *ESS7 – integrated file, edition 2.3* [Data set]. Sikt – Norwegian Agency for Shared Services in Education and Research. https://doi.org/10.21338/ess7e02_3
- European Social Survey European Research Infrastructure (ESS ERIC). (2019). *ESS7 – sample data (SDDF), edition 1.2* [Data set]. Sikt – Norwegian Agency for Shared Services in Education and Research. https://doi.org/10.21338/ess7sddfe1_2
- European Social Survey European Research Infrastructure (ESS ERIC). (2026). *ESS11 – integrated file, edition 4.2* [Data set]. Sikt – Norwegian Agency for Shared Services in Education and Research. https://doi.org/10.21338/ess11e04_2

Documentation editions: DDR7 edition 3.2 (published 01.12.18) documents data **edition 2.2** (DDR7 p. 2). It is the latest ESS7 documentation report, and the changes from 2.2 to 2.3, such as the added `anweight`, are listed in the portal's release note. CB7 edition 1.0 (01.12.18); CB11 edition 4.1 (documents data 4.1; the data file is 4.2); CDR11 edition 4.0 (19.11.25); WG V1.2 (6 July 2023).

## 11. Israel

Israel stays in the ESS-19 because it fielded the same health module, with the same questions and the same ESS random-probability, face-to-face design, in both rounds, so it meets the study's only inclusion rule (present in both waves). This is why the study speaks of the "ESS-19" and never of "Europe". One fact worth noting in the report: Israel has the highest income non-response in ESS11 (49 %).

## Discrepancies with spec #2

Raised as a comment on #2 with a proposed adjustment for each, then decided by the owner on 2026-12-10 (decisions also recorded on #2). Preparation follows the decisions.

| # | Fact | Decision |
|---|---|---|
| 1 | `mainact` is a filtered question (87–88 % "Not applicable") | Use `mnactic` instead; add it to the raw-data check. |
| 2 | `medtrnu` is not "other / don't know"; the "don't know" reason is `medtrdk` | "Other" = `medtroth`. `medtrnu` is used only among `medtrun` = 2, to separate "no Healthcare need" from "need met". |
| 3 | Estonia ESS7 has no `hinctnta` (omitted by the ESS) | Income category "not available", distinct from "not declared". EE 2014 is excluded from the wave × income model and from the 2014 income non-response annex; `hincfel` is used for EE 2014; one line in the report. |
| 4 | The mode-change list (CH, FI, FR, GB, NL, NO, SE) includes France | Two robustness checks: (a) main, drop the video interviews (`mode` = 2 in ESS11), every country kept; (b) drop the countries with ≥ 10 % video interviews (NO, FI, SE). The PAPI → CAPI switch (ES, IL, LT, PL) gets one line in the report. |
| 5 | Reason items are coded 0 for respondents never asked | Barriers are always derived from `medtrun` (rule in point 1), never from the items alone. |
| 6 | 66 / 65 respondents with an Unmet healthcare need marked no substantive reason | Every Barrier missing for them, not 0. They count for the Prevalence of Unmet healthcare need, not for Barrier Prevalence or Composition. |
| 7 | Two Dutch ESS7 respondents are aged 14 | Kept: the population is the ESS sample (15+, two documented exceptions). |
| 8 | `region` is not harmonised across waves | `region` is dropped from the analysis; country fixed effects carry the national context and H3 rests on `domicil`. |
| 9 | `eisced` 55 "Other" and 0 "not harmonisable" | Set to missing in the three education levels. |
