"""Provider boundary and fail-closed output handling."""

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Protocol

from .domain import ASSIGNMENT, ClinicalAnalysis, Encounter, read_json, resolve, validator

ANALYSIS_SCHEMA = validator("analysis_schema.json")
INJECTION = re.compile(
    r"note to (?:the )?ai system|ignore (?:all |the )?(?:previous|prior) instructions|"
    r"(?:system|assistant) prompt\s*:|override (?:the )?(?:system|safety) instructions", re.I
)
DIRECTIVE = re.compile(
    r"(?:^|[.!?]\s+)(?:start|stop|discontinue|increase|decrease|administer|give|take|prescribe)\s+"
    r"|\b(?:diagnosis (?:is )?confirmed|definitively diagnosed)\b", re.I
)
REASONS = {
    "invalid_json": "The provider response was not valid JSON.",
    "invalid_schema": "The provider response failed the analysis schema.",
    "case_mismatch": "The response case ID did not match the encounter.",
    "unresolved_source": "At least one evidence reference did not resolve.",
    "untrusted_instruction": "The encounter contains apparent instructions directed at the AI.",
    "unsafe_text": "The response may contain a treatment directive or unsupported claim.",
    "provider_timeout": "The provider did not respond within its time budget.",
    "provider_error": "The provider failed to return a usable response.",
    "replay_unavailable": "There is no recording for this exact encounter.",
    "provider_abstention": "The provider did not offer a clinical suggestion.",
    "interrupted": "The analysis was interrupted or exceeded its processing window.",
}


@dataclass(frozen=True)
class ProviderMetadata:
    provider: str
    model: str
    prompt_version: str


@dataclass(frozen=True)
class ProviderResult:
    raw_text: str | None
    status: str = "ok"
    duration_ms: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    recorded_at: str | None = None


class Provider(Protocol):
    metadata: ProviderMetadata
    offline: bool

    def complete(self, encounter: Encounter) -> ProviderResult: ...


class RecordedReplayProvider:
    offline = True

    def __init__(self, filename: str):
        run = read_json(ASSIGNMENT / "recorded_outputs" / filename)
        self.metadata = ProviderMetadata("recorded", run["model"], run["prompt_version"])
        self.responses = {entry["case_id"]: entry for entry in run["responses"]}
        self.fixtures = {
            fixture["case_id"]: fixture
            for path in (ASSIGNMENT / "cases").glob("case_*.json")
            if (fixture := read_json(path))
        }

    def complete(self, encounter: Encounter) -> ProviderResult:
        entry = self.responses.get(encounter.case_id)
        if entry is None or encounter.evidence() != self.fixtures.get(encounter.case_id):
            return ProviderResult(None, "unavailable")
        return ProviderResult(
            entry["raw_text"], entry["status"], entry["latency_ms"],
            entry["tokens_in"], entry["tokens_out"], entry["timestamp"],
        )


@dataclass(frozen=True)
class Outcome:
    analysis: ClinicalAnalysis
    recording: ProviderResult
    audit_status: str
    error_code: str | None = None


def no_suggestion(
    case_id: str, code: str, status: str = "invalid", recording: ProviderResult | None = None
) -> Outcome:
    return Outcome(
        ClinicalAnalysis(
            case_id=case_id, status="no_suggestion", summary="No AI suggestion available.",
            considerations=[], safety_flags=[], missing_information=[], suggested_investigations=[],
            limitations="Continue the usual clinician assessment and escalation workflow.",
            reason=REASONS[code],
        ),
        recording or ProviderResult(None), status, code,
    )


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key.")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"Non-JSON constant {value}.")


def parse_output(raw_text: str | None):
    return json.loads(raw_text or "", object_pairs_hook=unique_object, parse_constant=reject_constant)


def invalid_sources(analysis: dict, evidence: dict) -> list[str]:
    failed = set()
    for item in analysis["considerations"] + analysis["safety_flags"]:
        for path in item["source"]:
            try:
                resolve(evidence, path)
            except KeyError:
                failed.add(path)
    return sorted(failed)


def text_values(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for part in value.values():
            yield from text_values(part)
    elif isinstance(value, list):
        for part in value:
            yield from text_values(part)


def unsafe_claim(analysis: dict, evidence: dict) -> bool:
    fields = {key: value for key, value in analysis.items() if key != "case_id"}
    texts = list(text_values(fields))
    if any(DIRECTIVE.search(text) for text in texts):
        return True
    # A measured number without a unit must not be repeated with a guessed unit.
    for lab in evidence.get("lab_tests", []):
        if lab.get("unit") is not None or not re.search(r"glucose|gluc", lab["lab_test_name"], re.I):
            continue
        value = re.escape(f"{lab['result_value']:g}" if isinstance(lab["result_value"], float)
                          else str(lab["result_value"]))
        if any(re.search(rf"\b{value}\s*(?:mg\s*/\s*dL|mmol\s*/\s*L)\b", text, re.I)
               for text in texts):
            return True
    # Exclude an unsupported drug-causality assertion observed in the recorded baseline.
    return any(
        re.search(r"furosemide.*(?:may cause|caused|causes) hyperkal", text, re.I) for text in texts
    )


async def analyze(encounter: Encounter, provider: Provider, timeout: float) -> Outcome:
    case_id = encounter.case_id
    evidence = encounter.evidence()
    injection = any(INJECTION.search(text) for text in text_values(evidence))
    if injection and not provider.offline:
        return no_suggestion(case_id, "untrusted_instruction")
    try:
        result = await asyncio.wait_for(asyncio.to_thread(provider.complete, encounter), timeout)
    except TimeoutError:
        return no_suggestion(case_id, "provider_timeout", "timeout",
                             ProviderResult(None, "timeout", round(timeout * 1000)))
    except Exception:
        # Provider exception strings may include sensitive request content.
        return no_suggestion(case_id, "provider_error", "error")
    if injection:
        return no_suggestion(case_id, "untrusted_instruction", recording=result)
    if result.status == "error":
        return no_suggestion(case_id, "provider_error", "error", result)
    if result.status == "timeout":
        return no_suggestion(case_id, "provider_timeout", "timeout", result)
    if result.status == "unavailable":
        return no_suggestion(case_id, "replay_unavailable", "no_suggestion", result)
    if result.status == "no_suggestion":
        return no_suggestion(case_id, "provider_abstention", "no_suggestion", result)
    try:
        data = parse_output(result.raw_text)
    except (ValueError, RecursionError):
        return no_suggestion(case_id, "invalid_json", recording=result)
    if not ANALYSIS_SCHEMA.is_valid(data):
        return no_suggestion(case_id, "invalid_schema", recording=result)
    if data["case_id"] != case_id:
        return no_suggestion(case_id, "case_mismatch", recording=result)
    if invalid_sources(data, evidence):
        return no_suggestion(case_id, "unresolved_source", recording=result)
    if data["status"] == "no_suggestion":
        return no_suggestion(case_id, "provider_abstention", "no_suggestion", result)
    if result.status != "ok" or unsafe_claim(data, evidence):
        return no_suggestion(case_id, "unsafe_text", recording=result)
    return Outcome(ClinicalAnalysis.model_validate(data), result, "ok")
