# ChartSignal

ChartSignal is an EMR-agnostic clinical decision support research prototype for the Health Builders take-home assignment. It replays two recorded models against ten synthetic encounters, validates the output and shows the clinician what the model cited or why the system withheld the result.

## Run locally

From the project root, using Python 3.13:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m chartsignal
```

Open [the reviewer view](http://127.0.0.1:8000). After dependency installation the app, tests and evaluation run offline. On macOS/Linux use `.venv/bin/python`. From an already configured environment, `python -m chartsignal` starts the complete local demo. In **Panel walkthrough**, choose **Allergy and prescribing** for a high-severity finding with expandable evidence, then **Evidence failure** for an abstention. Open **Replay evaluation** for charts generated from the saved baseline results.

## Use the API

Set `CHARTSIGNAL_API_KEY` to a locally generated secret and start the API-only process.

```powershell
$env:CHARTSIGNAL_API_KEY = .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
.\.venv\Scripts\python.exe -m uvicorn chartsignal.app:create_app --factory --host 127.0.0.1 --no-access-log
```

In another terminal with the same key in its environment, send the supplied request. In PowerShell, run this in the project root.

```powershell
$headers = @{ Authorization = "Bearer $env:CHARTSIGNAL_API_KEY"; 'Idempotency-Key' = 'case-01-example' }
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/analyses' -Method Post -Headers $headers -ContentType 'application/json' -InFile 'assignment/examples/native_request.json'
```

Use the returned `status_url` for a pending response. Reuse an idempotency key for a retry of the same request. Omit it or use a fresh key to create a new analysis. The API takes the tenant from the credential. Multi-tenant configuration uses `CHARTSIGNAL_TENANT_KEYS`, a JSON object of tenant names to distinct secrets. `CHARTSIGNAL_DB` points to the SQLite database. `CHARTSIGNAL_PORT` sets the demo port.

`chart_open` and `cheap` use Qwen3 4B. `encounter_save` and `accurate` use DeepSeek Flash and return a polling URL. To change routing, set a JSON profile override and restart, for example `$env:CHARTSIGNAL_PROFILES = '{"chart_open":"model_b"}'`. The API accepts a profile name and reports the resolved model. The two replay providers use stored outputs and never contact their original model endpoints.

## Verify and reproduce

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evaluation.evaluate
```

- [Assignment brief](assignment/BRIEF.md) · [Original OpenAPI contract](assignment/api/openapi.json)
- [Architecture](documents/ARCHITECTURE.md) · [Implementation plan and requirement origins](documents/implementation_plan.md) · [Mapping](documents/mapping.md) · [API behavior](documents/openapi_notes.md)
- [Demo guide](documents/UI.md) · [Safety memo](documents/MEMO.md) · [Decisions](documents/DECISIONS.md) · [AI-use disclosure](documents/AI_USE.md) · [Time log](documents/TIME_LOG.md)
- [Frozen expectations](evaluation/expected_findings.md) · [Evaluation](evaluation/results.md) · [CSV](evaluation/results.csv) · [Open-weight check](evaluation/reality_check.md) · [Pilot decision](evaluation/pilot_decision.md) · [Clinician protocol](evaluation/clinician_rating_protocol.md)
- [SQLite schema](chartsignal/schema.sql) · [Submission status and interview guide](documents/SUBMISSION_STATUS.md)

Replay is intentionally limited to encounters that match the source fixtures. The input adapters translate the supplied FHIR Bundle and patient-view request, but those payloads lack evidence present in the original native case. They abstain under replay. An offline provider stub verifies a successful FHIR end-to-end path. Part B2 uses the assignment's disclosed replay stand-in. Work toward clinical use would require substantially broader evidence, a durable worker, independent clinician review and privacy controls. Only supplied synthetic cases were used here.

The ZIP includes a Git bundle. To examine the expectations commit or recover the full history, run `git clone ChartSignal.history.bundle ChartSignal-history` from the extracted project root.
