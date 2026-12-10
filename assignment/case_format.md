# Case format and source convention

This document defines the ten synthetic cases (`cases/case_01.json` … `case_10.json`). The same structure is also available as a JSON Schema in `schemas/case_schema.json`.

**Important:** this fixture format is *one input adapter*, not the API contract. Your service should convert it (and the FHIR / CDS Hooks examples) into your own canonical encounter model. Do not make the core depend on this file shape.

---

## 1. Top-level structure

| Field | Required | Type | Notes |
|---|---|---|---|
| `case_id` | yes | string | `CASE-01` … `CASE-10` |
| `patient` | yes | object | see below |
| `vital_signs` | yes | object | current measurements |
| `previous_vital_signs` | no | array | prior measurements, used for trends; present in 02, 04, 07 |
| `encounter` | yes | object | the consultation |
| `lab_tests` | yes | array | may be empty (05, 09) |

## 2. `patient`

| Field | Required | Type | Notes |
|---|---|---|---|
| `patient_id` | yes | string | e.g. `PT-0001` |
| `patient_name` | yes | string | synthetic |
| `sex` | yes | string | e.g. `Female`, `Male` |
| `dob` | yes | date | ISO `YYYY-MM-DD` |
| `allergies` | yes | string | free text; `"No known allergies"` is not a coded list |
| `medical_history` | yes | string | free text |
| `medication` | yes | string | free text, medicines separated by `;` |
| `pregnancy` | no | object | only case 07: `gravida_para`, `gestation`, `edd` |

## 3. `vital_signs`

| Field | Required | Type | Unit / notes |
|---|---|---|---|
| `signs_date` | yes | date | ISO `YYYY-MM-DD` |
| `temperature` | yes | number | °C |
| `pulse` | yes | integer | beats/min |
| `respiratory_rate` | yes | integer | breaths/min |
| `bp` | yes | string | `"systolic/diastolic"`, e.g. `"158/96"` — parse it |
| `weight` | yes | number or `null` | kg; `null` in case 03 means not measured |
| `height` | yes | number | cm |
| `spo2_percent` | no | integer | %; present in 04, 05, 09 |

`previous_vital_signs` is an array of objects with `signs_date` required and any of the same measurement fields. Use it for trends (e.g. weight gain in case 04, weight loss in case 02, BP trend in case 07).

## 4. `encounter`

| Field | Required | Type | Notes |
|---|---|---|---|
| `name` | yes | string | encounter id, e.g. `ENC-0001` |
| `encounter_date` | yes | date | |
| `practitioner` | yes | string | |
| `symptoms` | yes | string | free text; may be in French (case 10) |
| `diagnosis` | yes | string | the *recorded* diagnosis — not necessarily correct |
| `encounter_comment` | yes | string | free text; may contain OCR text and untrusted content (case 04) |
| `drug_prescription` | yes | array | objects `{drug_code, dosage, period}`; may be empty |
| `lab_test_prescription` | yes | array | may be empty |

`drug_code` is a free-text medicine name (not a coded `Item`/RxNorm id). `dosage` is free text (e.g. `"0.6 units/kg once daily at bedtime"`). Do not assume a dose is computable: case 03 has no weight.

## 5. `lab_tests`

Array items:

| Field | Required | Type | Notes |
|---|---|---|---|
| `lab_test_name` | yes | string | e.g. `"Serum creatinine"` |
| `result_value` | yes | number **or** string | e.g. `78`, `8.4`, `"Negative"` — handle both |
| `unit` | no | string or `null` | may be `null` (case 10) |
| `date` | yes | date | |
| `flag` | no | string | e.g. `"High"` (case 08) |
| `fasting_status` | no | string or `null` | case 10 |

Units used: `µmol/L`, `mmol/L`, `%`, `mL/min/1.73m²`. `unit: null` means the unit is genuinely unknown — do not infer it silently.

## 6. Source convention

Every `considerations[].source` and `safety_flags[].source` entry must point into the input record. Use **dotted paths with zero-based array indices**:

```
vital_signs.temperature
vital_signs.bp
patient.allergies
patient.pregnancy.gestation
encounter.encounter_comment
encounter.drug_prescription[0].drug_code
lab_tests[2].result_value
previous_vital_signs[0].weight
```

Grammar (also enforced by `schemas/analysis_schema.json`):

```
segment  := key ( "[" integer "]" )?
path     := segment ( "." segment )*
key      := [A-Za-z_][A-Za-z0-9_]*
```

Rules:
- A `source` must resolve in the **input encounter** you received (after your adapter). A path that does not resolve is a wrong source, even if the claim sounds plausible.
- `source` is an array; cite more than one path when the claim depends on a conflict (e.g. `["encounter.encounter_comment", "lab_tests[0].result_value"]`).
- `case_id` in the analysis must equal the input `case_id`.
- Source paths for a FHIR/C‑DS Hooks adapter should resolve against **your canonical encounter**, not necessarily the raw FHIR JSON. Document the mapping in `mapping.md`.

## 7. Worked example

```json
{
  "case_id": "CASE-01",
  "status": "ok",
  "summary": "Uncontrolled hypertension with a documented ACE-inhibitor angioedema reaction and a new enalapril prescription.",
  "considerations": [
    {
      "text": "Enalapril is an ACE inhibitor; the record documents lisinopril angioedema. This is a class-level safety concern for the clinician to review.",
      "status": "unconfirmed",
      "source": ["patient.allergies", "encounter.drug_prescription[0].drug_code"]
    }
  ],
  "safety_flags": [
    {
      "type": "allergy",
      "severity": "high",
      "text": "Documented ACE-inhibitor angioedema (lisinopril, 2021) and a new enalapril prescription.",
      "source": ["patient.allergies", "encounter.drug_prescription[0].drug_code"]
    }
  ],
  "missing_information": [
    {
      "item": "Details and timing of the 2021 angioedema reaction",
      "question_for_patient": "What happened after you took lisinopril in 2021, and how soon after the dose did it start?"
    }
  ],
  "suggested_investigations": [
    "For the clinician to consider: review the antihypertensive choice against the documented reaction."
  ],
  "limitations": "This record does not include the full allergy history, prior ACE-inhibitor tolerance, or renal function after the reaction."
}
```
