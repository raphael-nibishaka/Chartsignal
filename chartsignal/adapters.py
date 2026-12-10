"""Translate boundary payloads into and out of the canonical domain."""

import re
from collections import defaultdict
from datetime import date, datetime

from .domain import ClinicalAnalysis, Encounter, InputError, canonical, validator

CASE_SCHEMA = validator("case_schema.json")


def native(payload: dict) -> Encounter:
    error = next(CASE_SCHEMA.iter_errors(payload), None)
    if error:
        raise InputError(f"Native payload failed {error.validator} validation at {error.json_path}.")
    return canonical(payload)


VITAL = {
    "8310-5": ("temperature", "Cel"),
    "8867-4": ("pulse", "/min"),
    "9279-1": ("respiratory_rate", "/min"),
    "29463-7": ("weight", "kg"),
    "8302-2": ("height", "cm"),
    "2708-6": ("spo2_percent", "%"),
    "59408-5": ("spo2_percent", "%"),
}


def code(concept: dict) -> str | None:
    return next(
        (item["code"] for item in concept.get("coding", [])
         if item.get("system") == "http://loinc.org" and "code" in item),
        None,
    )


def label(concept: dict) -> str | None:
    return concept.get("text") or next(
        (item["display"] for item in concept.get("coding", []) if item.get("display")),
        None,
    )


def day(value: str) -> str:
    if "T" in value:
        return datetime.fromisoformat(value).date().isoformat()
    return date.fromisoformat(value).isoformat()


def quantity(item: dict, unit: str):
    value = item.get("valueQuantity", {})
    if value.get("system") == "http://unitsofmeasure.org" and value.get("code") == unit:
        number = value.get("value")
        if type(number) in (int, float):
            return number
    return None


def bundle_entries(payload: dict) -> list[dict]:
    if payload.get("resourceType") != "Bundle" or not isinstance(payload.get("entry"), list):
        raise InputError("Expected a FHIR Bundle with an entry array.")
    return [entry["resource"] for entry in payload["entry"]]


def fhir(payload: dict) -> Encounter:
    try:
        return normalize_fhir(bundle_entries(payload))
    except (KeyError, TypeError, ValueError, AttributeError, OverflowError) as exc:
        raise InputError("Malformed FHIR resource or unsupported field format.") from exc


def normalize_fhir(resources: list[dict]) -> Encounter:
    by_type = defaultdict(list)
    for resource in resources:
        by_type[resource["resourceType"]].append(resource)
    if len(by_type["Patient"]) != 1 or len(by_type["Encounter"]) != 1:
        raise InputError("Bundle must contain exactly one Patient and one Encounter.")
    person, visit = by_type["Patient"][0], by_type["Encounter"][0]
    patient_id, visit_id = person["id"], visit["id"]
    patient_ref, visit_ref = f"Patient/{patient_id}", f"Encounter/{visit_id}"
    if visit.get("subject", {}).get("reference") != patient_ref:
        raise InputError("Encounter subject does not match the bundled patient.")
    identifiers = {item["value"] for item in visit.get("identifier", [])
                   if item.get("system") == "urn:chartsignal:case-id"}
    fixture_id = re.fullmatch(r"ENC-00([0-9]{2})", visit_id)
    if not identifiers and fixture_id:
        identifiers.add(f"CASE-{fixture_id[1]}")
    if len(identifiers) != 1 or not all(re.fullmatch(r"CASE-[0-9]{2}", x) for x in identifiers):
        raise InputError("Provide one synthetic encounter identifier using urn:chartsignal:case-id.")
    patient = {"patient_id": patient_id}
    names = person.get("name", [])
    if names:
        name = names[0]
        display = name.get("text") or " ".join([*name.get("given", []), name.get("family", "")]).strip()
        if display:
            patient["patient_name"] = display
    for original, field in (("gender", "sex"), ("birthDate", "dob")):
        if person.get(original):
            patient[field] = person[original]
    consultation = {"name": visit_id}
    start = visit.get("period", {}).get("start")
    visit_day = day(start) if start else None
    if visit_day:
        consultation["encounter_date"] = visit_day
    reasons = [value for item in visit.get("reasonCode", []) if (value := label(item))]
    if reasons:
        consultation["symptoms"] = "; ".join(reasons)

    def belongs(item: dict, patient_field: str = "subject") -> bool:
        return (item.get(patient_field, {}).get("reference") == patient_ref
                and item.get("encounter", {}).get("reference") in (None, visit_ref))

    conditions = [value for item in by_type["Condition"] if belongs(item)
                  and (value := label(item.get("code", {})))]
    if conditions:
        patient["medical_history"] = "; ".join(conditions)
    allergies = []
    for item in by_type["AllergyIntolerance"]:
        if not belongs(item, "patient"):
            continue
        substance = label(item.get("code", {}))
        manifestations = [value for reaction in item.get("reaction", [])
                          for concept in reaction.get("manifestation", [])
                          if (value := label(concept))]
        if substance:
            allergies.append(": ".join([substance, *manifestations]))
    if allergies:
        patient["allergies"] = "; ".join(allergies)

    documented, proposed = [], []
    for item in by_type["MedicationRequest"]:
        if not belongs(item):
            continue
        medicine = label(item.get("medicationCodeableConcept", {}))
        if not medicine:
            continue
        dosage = "; ".join(x["text"] for x in item.get("dosageInstruction", []) if x.get("text"))
        if item.get("status") == "active" and item.get("intent") == "order":
            documented.append(" ".join(filter(None, (medicine, dosage))))
        elif (item.get("status") == "draft" and item.get("intent") in {"order", "proposal", "plan"}
              and item.get("encounter", {}).get("reference") == visit_ref):
            proposed.append({"drug_code": medicine, **({"dosage": dosage} if dosage else {})})
    if documented:
        patient["medication"] = "; ".join(documented)
    if proposed:
        consultation["drug_prescription"] = proposed

    labs = []
    measurements = defaultdict(dict)
    for observation in by_type["Observation"]:
        if not belongs(observation) or observation.get("status") not in {"final", "amended", "corrected"}:
            continue
        effective = observation.get("effectiveDateTime")
        if not effective:
            continue
        measured_day = day(effective)
        concept = observation.get("code", {})
        loinc = code(concept)
        if loinc in VITAL:
            field, unit = VITAL[loinc]
            number = quantity(observation, unit)
            if number is not None:
                put_vital(measurements[measured_day], field, number)
        elif loinc == "85354-9":
            components = {code(component["code"]): quantity(component, "mm[Hg]")
                          for component in observation.get("component", [])}
            pair = [components.get(key) for key in ("8480-6", "8462-4")]
            if all(value is not None and int(value) == value and value > 0 for value in pair):
                put_vital(measurements[measured_day], "bp", "/".join(str(int(v)) for v in pair))
        elif any(coding.get("code") == "laboratory" for category in observation.get("category", [])
                 for coding in category.get("coding", [])):
            name = label(concept)
            value_quantity = observation.get("valueQuantity", {})
            value = value_quantity.get("value", observation.get("valueString"))
            if name and value is not None:
                row = {"lab_test_name": name, "result_value": value, "date": measured_day}
                if value_quantity:
                    row["unit"] = value_quantity.get("unit") or value_quantity.get("code")
                labs.append(row)

    result = {"case_id": next(iter(identifiers)), "patient": patient, "encounter": consultation}
    if labs:
        result["lab_tests"] = labs
    if visit_day and measurements.get(visit_day):
        result["vital_signs"] = {"signs_date": visit_day, **measurements[visit_day]}
    previous = [{"signs_date": when, **measurements[when]} for when in sorted(measurements)
                if visit_day and when < visit_day and measurements[when]]
    if previous:
        result["previous_vital_signs"] = previous
    return canonical(result)


def put_vital(group: dict, field: str, value):
    if field in group and group[field] != value:
        raise InputError("Conflicting FHIR vital signs for the same day.")
    group[field] = value


def cds_input(payload: dict) -> Encounter:
    try:
        if payload.get("hook") != "patient-view" or not payload.get("hookInstance"):
            raise InputError("Expected a patient-view hook with hookInstance.")
        context, prefetch = payload["context"], payload["prefetch"]
        patient, encounter_id = prefetch["patient"], context["encounterId"]
        if patient["id"] != context["patientId"]:
            raise InputError("Prefetch patient differs from the hook context.")
        visit = prefetch.get("encounter") or {
            "resourceType": "Encounter", "id": encounter_id,
            "subject": {"reference": f"Patient/{patient['id']}"},
        }
        if visit["id"] != encounter_id:
            raise InputError("Prefetch encounter differs from the hook context.")
        resources = [patient, visit]
        for key in ("observations", "allergies", "medications", "conditions"):
            if key in prefetch:
                resources.extend(bundle_entries(prefetch[key]))
        return normalize_fhir(resources)
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise InputError("Malformed or incomplete patient-view prefetch.") from exc


def native_output(analysis: ClinicalAnalysis) -> dict:
    return analysis.model_dump(exclude_unset=True)


def cds_output(analysis: ClinicalAnalysis) -> dict:
    def card(title: str, indicator: str, detail: str, paths=()):
        evidence = f" Evidence: {', '.join(paths)}." if paths else ""
        return {"summary": title, "indicator": indicator, "detail": detail + evidence,
                "source": {"label": "ChartSignal", "topic": {
                    "system": "urn:chartsignal:source", "code": "encounter-evidence",
                    "display": ", ".join(paths) if paths else "Clinical review",
                }}}

    if analysis.status == "no_suggestion":
        return {"cards": [card("No AI suggestion available", "info", analysis.reason or "")]}
    cards = [
        card(f"{flag.severity.title()} severity · {flag.type.replace('_', ' ')}",
             {"high": "critical", "medium": "warning", "low": "info"}[flag.severity],
             flag.text, flag.source)
        for flag in analysis.safety_flags
    ]
    cards.extend(card("Unconfirmed consideration", "info", item.text, item.source)
                 for item in analysis.considerations)
    if analysis.missing_information:
        questions = [item.question_for_patient for item in analysis.missing_information]
        information = card("Clarify missing information", "info", " ".join(questions))
        information["suggestions"] = [
            {"label": f"Review {item.item}", "actions": []} for item in analysis.missing_information
        ]
        information["selectionBehavior"] = "any"
        cards.append(information)
    return {"cards": cards}
