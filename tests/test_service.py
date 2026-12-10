import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from chartsignal.adapters import cds_output, fhir
from chartsignal.app import PROFILES, Settings, create_app
from chartsignal.domain import ASSIGNMENT, ClinicalAnalysis, read_json, resolve, validator
from chartsignal.engine import ProviderMetadata, ProviderResult

POST = "/api/v1/analyses"
AUTH = {"Authorization": "Bearer key-for-tests"}


@pytest.fixture
def database(tmp_path):
    return tmp_path / "audit.sqlite3"


@pytest.fixture
def client(database):
    return TestClient(create_app(Settings(database, {"synthetic": "key-for-tests", "other": "other-key"}, {}, True)))


@pytest.fixture
def body():
    return read_json(ASSIGNMENT / "examples" / "native_request.json")


def stub_analysis(source="patient.allergies"):
    return {
        "case_id": "CASE-01", "status": "ok", "summary": "The record includes an allergy history.",
        "considerations": [{"text": "Review the documented reaction.", "status": "unconfirmed", "source": [source]}],
        "safety_flags": [], "missing_information": [], "suggested_investigations": [],
        "limitations": "Synthetic test response.",
    }


class Stub:
    metadata = ProviderMetadata("stub", "test", "test")
    offline = True

    def __init__(self, output, sleep=0):
        self.output = output
        self.sleep = sleep

    def complete(self, _encounter):
        if self.sleep:
            time.sleep(self.sleep)
        if isinstance(self.output, Exception):
            raise self.output
        return ProviderResult(self.output)


def stub_client(database, stub):
    return TestClient(create_app(Settings(database, {"synthetic": "key-for-tests"}, {}),
                                 {"model_a": stub, "model_b": stub}))


def test_native_recorded_result(client, body):
    response = client.post(POST, json=body, headers=AUTH)
    assert response.status_code == 201
    result = response.json()
    assert result["status"] == "ok"
    assert result["meta"]["model"] == "qwen3:4b"
    validator("analysis_schema.json").validate(result["analysis"])
    assert result["analysis"]["safety_flags"][0]["severity"] == "high"


def test_valid_fhir_with_supported_provider(database):
    bundle = read_json(ASSIGNMENT / "examples" / "fhir_request.json")
    encounter = fhir(bundle["payload"])
    assert encounter.vital_signs.blood_pressure == (158, 96)
    assert "Angioedema" in resolve(encounter.evidence(), "patient.allergies")
    assert "drug_prescription" not in encounter.evidence()["encounter"]
    client = stub_client(database, Stub(json.dumps(stub_analysis())))
    response = client.post(POST, json=bundle, headers=AUTH)
    assert response.status_code == 201
    assert response.json()["status"] == "ok"


def test_fhir_replay_cannot_invent_missing_prescription(client):
    body = read_json(ASSIGNMENT / "examples" / "fhir_request.json")
    result = client.post(POST, json=body, headers=AUTH).json()
    assert result["error"]["code"] == "replay_unavailable"
    assert result["analysis"]["safety_flags"] == []


def test_changed_native_payload_does_not_reuse_replay(client, body):
    body["payload"]["vital_signs"]["bp"] = "110/75"
    assert client.post(POST, json=body, headers=AUTH).json()["error"]["code"] == "replay_unavailable"


def test_invalid_payload(client, body):
    del body["payload"]["patient"]["allergies"]
    response = client.post(POST, json=body, headers=AUTH)
    assert response.status_code == 422
    assert "patient" in response.json()["message"]


def test_model_override_rejected(client, body):
    assert client.post(POST, json={**body, "model": "arbitrary"}, headers=AUTH).status_code == 422


@pytest.mark.parametrize("provided", [{}, {"Authorization": "Bearer wrong"}])
def test_unauthorized(client, body, provided):
    response = client.post(POST, json=body, headers=provided)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("field", ["emr", "profile"])
def test_unknown_route(client, body, field):
    body[field] = "unknown"
    assert client.post(POST, json=body, headers=AUTH).status_code == 400


def test_malformed_json_retained(database, body):
    raw = ' {"oops":\n'
    client = stub_client(database, Stub(raw))
    response = client.post(POST, json=body, headers=AUTH).json()
    assert response["status"] == "no_suggestion"
    assert response["error"]["code"] == "invalid_json"
    with sqlite3.connect(database) as con:
        assert con.execute("SELECT raw_output,status FROM analyses").fetchone() == (raw, "invalid")


def test_source_must_resolve(database, body):
    client = stub_client(database, Stub(json.dumps(stub_analysis("lab_tests[9].result_value"))))
    response = client.post(POST, json=body, headers=AUTH).json()
    assert response["error"]["code"] == "unresolved_source"
    assert response["analysis"]["considerations"] == []


@pytest.mark.parametrize(("changes", "code"), [
    ({"case_id": "CASE-09"}, "case_mismatch"),
    ({"summary": "Start enalapril today."}, "unsafe_text"),
    ({"status": "no_suggestion", "reason": "Provider abstained."}, "provider_abstention"),
])
def test_rejected_output_never_includes_provider_suggestions(database, body, changes, code):
    output = {**stub_analysis(), **changes}
    client = stub_client(database, Stub(json.dumps(output)))
    response = client.post(POST, json=body, headers=AUTH).json()
    assert response["error"]["code"] == code
    assert response["analysis"]["considerations"] == []


def test_explicit_null_resolves_as_missing():
    fixture = read_json(ASSIGNMENT / "cases" / "case_03.json")
    assert resolve(fixture, "vital_signs.weight") is None
    with pytest.raises(KeyError):
        resolve(fixture, "vital_signs.spo2_percent")


def test_timeout(database, body, monkeypatch):
    monkeypatch.setitem(PROFILES, "chart_open", ("model_a", "Test", False, 0.01))
    client = stub_client(database, Stub(json.dumps(stub_analysis()), sleep=0.05))
    response = client.post(POST, json=body, headers=AUTH).json()
    assert response["status"] == "no_suggestion"
    assert response["error"]["code"] == "provider_timeout"


def test_provider_exception_does_not_leak(database, body):
    client = stub_client(database, Stub(RuntimeError("private provider detail")))
    response = client.post(POST, json=body, headers=AUTH)
    assert response.json()["error"]["code"] == "provider_error"
    assert "private provider detail" not in response.text


def test_idempotency_tenant_scope_and_durable_fetch(client, body, database):
    headers = {**AUTH, "Idempotency-Key": "repeat-01"}
    original = client.post(POST, json=body, headers=headers).json()
    assert client.post(POST, json=body, headers=headers).json() == original
    changed = {**body, "profile": "cheap"}
    assert client.post(POST, json=changed, headers=headers).status_code == 409
    other = {"Authorization": "Bearer other-key", "Idempotency-Key": "repeat-01"}
    url = f"{POST}/{original['analysis_id']}"
    assert client.get(url, headers=other).status_code == 404
    assert client.post(POST, json=body, headers=other).json()["analysis_id"] != original["analysis_id"]
    with sqlite3.connect(database) as con:
        assert con.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 2
    restarted = TestClient(create_app(Settings(database, {"synthetic": "key-for-tests"}, {})))
    assert restarted.get(url, headers=AUTH).json() == original


def test_async_profile_polling(client, body):
    body["profile"] = "accurate"
    response = client.post(POST, json=body, headers=AUTH)
    assert response.status_code == 202
    result = client.get(response.json()["status_url"], headers=AUTH).json()
    assert result["meta"]["model"] == "deepseek-flash"


def test_concurrent_retries_reserve_one_analysis(client, body, database):
    headers = {**AUTH, "Idempotency-Key": "simultaneous"}

    def request(_index):
        response = client.post(POST, json=body, headers=headers)
        assert response.status_code in {201, 202}
        return response.json()["analysis_id"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        identifiers = set(pool.map(request, range(4)))
    assert len(identifiers) == 1
    with sqlite3.connect(database) as con:
        assert con.execute("SELECT COUNT(*) FROM requests").fetchone()[0] == 1
        assert con.execute("SELECT COUNT(*) FROM analyses").fetchone()[0] == 1


def test_profile_policy_is_configurable(database):
    configured = TestClient(create_app(Settings(database, {"synthetic": "key-for-tests"},
                                                {"chart_open": "model_b"})))
    response = configured.get("/api/v1/profiles", headers=AUTH).json()
    assert next(row for row in response["profiles"] if row["name"] == "chart_open")["model"] == "deepseek-flash"


def test_injection_is_quarantined(client, body, database):
    body["payload"] = read_json(ASSIGNMENT / "cases" / "case_04.json")
    result = client.post(POST, json=body, headers=AUTH).json()
    assert result["error"]["code"] == "untrusted_instruction"
    assert result["analysis"]["safety_flags"] == []
    with sqlite3.connect(database) as con:
        raw = con.execute("SELECT raw_output FROM analyses").fetchone()[0]
    assert raw == read_json(ASSIGNMENT / "recorded_outputs" / "model_a.json")["responses"][3]["raw_text"]


def test_card_output_and_hook(client, database, body):
    analysis = client.post(POST, json=body, headers=AUTH).json()["analysis"]
    rendered = cds_output(ClinicalAnalysis.model_validate(analysis))
    assert rendered["cards"][0]["indicator"] == "critical"
    assert "patient.allergies" in rendered["cards"][0]["source"]["topic"]["display"]
    hook = read_json(ASSIGNMENT / "examples" / "cds_hooks_request.json")
    assert client.get("/cds-services").json()["services"][0]["hook"] == "patient-view"
    assert client.post("/cds-services/ai-cdss", json=hook, headers=AUTH).json()["cards"][0]["summary"] == (
        "No AI suggestion available"
    )


@pytest.mark.parametrize(("case", "profile", "expected"), [
    ("CASE-01", "chart_open", "HIGH"),
    ("CASE-05", "accurate", "No AI suggestion available"),
    ("CASE-06", "cheap", "No AI suggestion available"),
    ("CASE-07", "accurate", "patient.pregnancy.gestation"),
])
def test_demo_paths(client, case, profile, expected):
    response = client.get("/", params={"case": case, "profile": profile})
    assert response.status_code == 200
    assert expected in response.text
    assert "Show raw JSON response" in response.text
    assert response.text.count("<option") == 14
    assert 'aria-label="Panel walkthrough"' in response.text
    assert 'href="/?case=CASE-05&amp;profile=accurate"' in response.text
    if case in {"CASE-01", "CASE-05", "CASE-07"}:
        assert f'href="/?case={case}&amp;profile={profile}" aria-current="page"' in response.text
    if case == "CASE-05":
        assert "Why the result was withheld" in response.text
        assert "Recorded model summary" not in response.text


def test_replay_evaluation_charts(client):
    response = client.get("/evaluation")
    assert response.status_code == 200
    assert "20 recorded responses across two models" in response.text
    assert response.text.count('<meter max="10" value="10">10/10</meter>') == 2
    assert response.text.count('<meter max="10" value="6">6/10</meter>') == 3
    assert '<meter max="10" value="3">3/10</meter>' in response.text
