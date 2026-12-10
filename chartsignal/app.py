"""HTTP composition root for the ChartSignal synthetic prototype."""

import json
import os
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from fastapi import BackgroundTasks, Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict

from .adapters import cds_input, cds_output, fhir, native
from .domain import ASSIGNMENT, ClinicalAnalysis, Encounter, InputError, read_json
from .engine import Provider, RecordedReplayProvider, analyze
from .storage import Conflict, Store, pending
from .view import evaluation_view, show

PROFILES = {
    "chart_open": ("model_a", "Chart-open review", False, 3),
    "encounter_save": ("model_b", "Encounter-save review", True, 30),
    "cheap": ("model_a", "Low-cost replay", False, 10),
    "accurate": ("model_b", "Second review", True, 30),
}
INPUTS = {"native": native, "fhir": fhir, "cds-hooks": cds_input}


@dataclass
class Settings:
    database: Path
    credentials: dict[str, str]
    routing: dict[str, str]
    demo: bool = False

    @classmethod
    def from_env(cls):
        credentials = json.loads(os.getenv("CHARTSIGNAL_TENANT_KEYS", "{}"))
        single_key = os.getenv("CHARTSIGNAL_API_KEY")
        if single_key:
            credentials["synthetic"] = single_key
        routing = json.loads(os.getenv("CHARTSIGNAL_PROFILES", "{}"))
        return cls(Path(os.getenv("CHARTSIGNAL_DB", "chartsignal.sqlite3")), credentials, routing)


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    emr: str
    profile: str
    payload: dict
    metadata: dict | None = None


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def create_app(settings: Settings | None = None, providers: dict[str, Provider] | None = None):
    settings = settings or Settings.from_env()
    providers = providers if providers is not None else {
        model: RecordedReplayProvider(f"{model}.json") for model in ("model_a", "model_b")
    }
    if settings.routing.keys() - PROFILES.keys():
        raise ValueError("Unknown server profile override.")
    routing = {name: settings.routing.get(name, values[0]) for name, values in PROFILES.items()}
    if any(key not in providers for key in routing.values()):
        raise ValueError("Profile points to an unregistered provider.")
    if (any(not tenant or not isinstance(key, str) or not key.isascii() or not key
            for tenant, key in settings.credentials.items())
            or len(set(settings.credentials.values())) != len(settings.credentials)):
        raise ValueError("Tenant API keys must be unique, non-empty ASCII strings.")
    app = FastAPI(title="ChartSignal", version="1.0.0")
    store = Store(settings.database)

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError):
        headers = {"WWW-Authenticate": "Bearer"} if exc.status == 401 else None
        return JSONResponse({"code": exc.code, "message": exc.message}, exc.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def request_error(_request: Request, exc: RequestValidationError):
        problem = exc.errors()[0]
        location = ".".join(map(str, problem["loc"][:2]))
        return JSONResponse({"code": "invalid_request", "message": f"Invalid request at {location}."}, 422)

    @app.exception_handler(sqlite3.OperationalError)
    async def storage_error(_request: Request, _exc: sqlite3.OperationalError):
        return JSONResponse({"code": "storage_unavailable", "message": "Analysis storage is unavailable."},
                            503, headers={"Retry-After": "2"})

    def authenticate(authorization: Annotated[str | None, Header()] = None) -> str:
        scheme, _, key = (authorization or "").partition(" ")
        if scheme.lower() == "bearer" and key and key.isascii():
            for tenant, expected in settings.credentials.items():
                if secrets.compare_digest(key, expected):
                    return tenant
        raise ApiError(401, "unauthorized", "A valid bearer credential is required.")

    Tenant = Annotated[str, Depends(authenticate)]

    def profile_rows():
        return [
            {"name": name, "description": PROFILES[name][1],
             "provider": providers[key].metadata.provider, "model": providers[key].metadata.model}
            for name, key in routing.items()
        ]

    async def process(encounter: Encounter, profile: str, analysis_id: str) -> dict:
        result = await analyze(encounter, providers[routing[profile]], PROFILES[profile][3])
        return store.finish(analysis_id, result)

    async def submit(body: AnalysisRequest, tenant: str, key: str | None,
                     tasks: BackgroundTasks, force_sync: bool = False):
        adapter = INPUTS.get(body.emr)
        if adapter is None or body.profile not in routing:
            raise ApiError(400, "unknown_route", "Unknown EMR adapter or analysis profile.")
        declared_tenant = (body.metadata or {}).get("tenant")
        if declared_tenant is not None and declared_tenant != tenant:
            raise ApiError(403, "tenant_mismatch", "Metadata tenant differs from the credential.")
        if key is not None and (not key.strip() or len(key) > 128):
            raise ApiError(422, "invalid_key", "Idempotency-Key must contain 1 to 128 characters.")
        try:
            encounter = adapter(body.payload)
            analysis_id, created = store.reserve(
                tenant, key, body.model_dump(exclude_unset=True), encounter.case_id, body.profile,
                providers[routing[body.profile]].metadata, PROFILES[body.profile][3],
            )
        except InputError as exc:
            raise ApiError(422, "invalid_payload", str(exc)) from exc
        except Conflict as exc:
            raise ApiError(409, "idempotency_conflict", "This key belongs to a different request.") from exc
        except ValueError as exc:
            raise ApiError(422, "invalid_payload", "Request contains a non-finite or invalid value.") from exc
        if not created:
            return store.get(tenant, analysis_id)
        if not force_sync and (PROFILES[body.profile][2] or not providers[routing[body.profile]].offline):
            tasks.add_task(process, encounter, body.profile, analysis_id)
            return pending(analysis_id)
        return await process(encounter, body.profile, analysis_id)

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "version": "1.0.0",
                "providers": sorted({providers[k].metadata.provider for k in routing.values()}),
                "profiles": list(routing)}

    @app.get("/api/v1/profiles")
    def profiles(_tenant: Tenant):
        return {"profiles": profile_rows()}

    @app.post("/api/v1/analyses", status_code=201)
    async def create(body: AnalysisRequest, tenant: Tenant, tasks: BackgroundTasks,
                     key: Annotated[str | None, Header(alias="Idempotency-Key")] = None):
        result = await submit(body, tenant, key, tasks)
        return JSONResponse(result, 202 if result["status"] == "pending" else 201)

    @app.get("/api/v1/analyses/{analysis_id}")
    def fetch(analysis_id: str, tenant: Tenant):
        result = store.get(tenant, analysis_id)
        if result is None:
            raise ApiError(404, "analysis_not_found", "No analysis was found.")
        return result

    @app.get("/cds-services")
    def discovery():
        return {"services": [{
            "id": "ai-cdss", "hook": "patient-view", "title": "ChartSignal",
            "description": "Synthetic clinical review with prefetch only.",
            "prefetch": {
                "patient": "Patient/{{context.patientId}}",
                "encounter": "Encounter/{{context.encounterId}}",
                "observations": "Observation?patient={{context.patientId}}&encounter={{context.encounterId}}",
                "allergies": "AllergyIntolerance?patient={{context.patientId}}",
                "medications": "MedicationRequest?patient={{context.patientId}}",
                "conditions": "Condition?patient={{context.patientId}}",
            },
        }]}

    @app.post("/cds-services/ai-cdss")
    async def cards(payload: dict, tenant: Tenant, tasks: BackgroundTasks):
        if not providers[routing["chart_open"]].offline:
            raise ApiError(503, "hook_unavailable", "This hook requires an offline provider.")
        body = AnalysisRequest(emr="cds-hooks", profile="chart_open", payload=payload)
        result = await submit(body, tenant, None, tasks, force_sync=True)
        return cds_output(ClinicalAnalysis.model_validate(result["analysis"]))

    if settings.demo:
        fixtures = {row["case_id"]: row for file in sorted((ASSIGNMENT / "cases").glob("case_*.json"))
                    if (row := read_json(file))}

        @app.get("/evaluation", response_class=HTMLResponse)
        def evaluations():
            return evaluation_view()

        @app.get("/", response_class=HTMLResponse)
        async def demo(tasks: BackgroundTasks, case: str | None = None, profile: str = "chart_open"):
            result = None
            if case is not None:
                if case not in fixtures or profile not in routing:
                    raise ApiError(400, "invalid_selection", "Select a listed case and profile.")
                body = AnalysisRequest(emr="native", profile=profile, payload=fixtures[case])
                result = await submit(body, "reviewer", None, tasks, force_sync=True)
            return show(fixtures, profile_rows(), case, profile, result)

    return app
