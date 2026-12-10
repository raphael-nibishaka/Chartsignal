"""EMR-independent clinical data and evidence view."""

import json
import re
from datetime import date
from pathlib import Path
from typing import Literal

from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ConfigDict, ValidationError

ROOT = Path(__file__).resolve().parents[1]
ASSIGNMENT = ROOT / "assignment"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validator(name: str):
    return Draft202012Validator(
        read_json(ASSIGNMENT / "schemas" / name), format_checker=FormatChecker()
    )


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Pregnancy(Record):
    gravida_para: str
    gestation: str
    edd: date


class Patient(Record):
    patient_id: str
    patient_name: str | None = None
    sex: str | None = None
    dob: date | None = None
    allergies: str | None = None
    medical_history: str | None = None
    medication: str | None = None
    pregnancy: Pregnancy | None = None


class VitalSigns(Record):
    signs_date: date | None = None
    temperature: float | None = None
    pulse: int | None = None
    respiratory_rate: int | None = None
    bp: str | None = None
    weight: float | None = None
    height: float | None = None
    spo2_percent: int | None = None

    @property
    def blood_pressure(self) -> tuple[int, int] | None:
        if self.bp is None:
            return None
        systolic, diastolic = self.bp.split("/")
        return int(systolic), int(diastolic)


class Medication(Record):
    drug_code: str
    dosage: str | None = None
    period: str | None = None


class Consultation(Record):
    name: str
    encounter_date: date | None = None
    practitioner: str | None = None
    symptoms: str | None = None
    diagnosis: str | None = None
    encounter_comment: str | None = None
    drug_prescription: list[Medication] | None = None
    lab_test_prescription: list[dict] | None = None


class LaboratoryResult(Record):
    lab_test_name: str
    result_value: float | str
    date: date
    unit: str | None = None
    flag: str | None = None
    fasting_status: str | None = None


class Encounter(Record):
    case_id: str
    patient: Patient
    vital_signs: VitalSigns | None = None
    previous_vital_signs: list[VitalSigns] | None = None
    encounter: Consultation
    lab_tests: list[LaboratoryResult] | None = None

    def evidence(self) -> dict:
        # Explicit nulls are evidence of missing measurements; absent fields stay absent.
        return self.model_dump(mode="json", exclude_unset=True)


class Consideration(Record):
    text: str
    status: Literal["unconfirmed"]
    source: list[str]


class SafetyFlag(Record):
    type: Literal["allergy", "interaction", "dose", "red_flag", "data_conflict", "other"]
    severity: Literal["high", "medium", "low"]
    text: str
    source: list[str]


class MissingInformation(Record):
    item: str
    question_for_patient: str


class ClinicalAnalysis(Record):
    case_id: str
    status: Literal["ok", "no_suggestion"]
    summary: str
    considerations: list[Consideration]
    safety_flags: list[SafetyFlag]
    missing_information: list[MissingInformation]
    suggested_investigations: list[str]
    limitations: str
    reason: str | None = None


SEGMENT = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)(?:\[([0-9]+)\])?")


def resolve(record: dict, path: str):
    node = record
    for segment in path.split("."):
        match = SEGMENT.fullmatch(segment)
        if match is None or not isinstance(node, dict):
            raise KeyError(path)
        key, index = match.groups()
        node = node[key]
        if index is not None:
            if not isinstance(node, list) or len(index) > 12 or int(index) >= len(node):
                raise KeyError(path)
            node = node[int(index)]
    return node


class InputError(Exception):
    """Safe client-facing adapter error."""


def canonical(data: dict) -> Encounter:
    try:
        return Encounter.model_validate(data)
    except ValidationError as exc:
        location = ".".join(map(str, exc.errors(include_input=False)[0]["loc"]))
        raise InputError(f"Invalid clinical field at {location}.") from exc
