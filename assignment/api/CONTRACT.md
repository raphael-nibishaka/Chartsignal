# API contract (v1)

This is the integration boundary. It is deliberately EMR-neutral: any EMR that can make an authenticated HTTP request and map its encounter to one of the supported input shapes can use it.

`openapi.json` is the machine-readable contract; this document explains the intent.

## 1. Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/analyses` | Create an analysis for one encounter |
| `GET` | `/api/v1/analyses/{analysis_id}` | Poll a pending analysis / fetch a completed one |
| `GET` | `/api/v1/health` | Liveness + configured providers/profiles |
| `GET` | `/api/v1/profiles` | Approved profiles and their resolved model policy |
| `GET` | `/cds-services` | Optional: CDS Hooks discovery |
| `POST` | `/cds-services/ai-cdss` | Optional: CDS Hooks `patient-view` endpoint |

## 2. Request

```json
{
  "emr": "native",
  "profile": "chart_open",
  "payload": { ... },
  "metadata": { "tenant": "clinic-a", "emr_name": "frappe-health", "emr_version": "..." }
}
```

- `emr`: `native` (fixture format), `fhir` (FHIR R4 Bundle), or `cds-hooks` (CDS Hooks `patient-view` request).
- `profile`: `chart_open`, `encounter_save`, `cheap`, or `accurate`. **The caller must not send a raw provider or model name.** The server maps the profile to an approved provider/model and returns the resolved model in `meta`.
- `payload`: the encounter in the chosen shape.
- `metadata`: optional routing/telemetry. Never put PHI here.

Headers:
- `Authorization: Bearer <token>` (required).
- `Idempotency-Key: <client-generated>` (recommended; required by the test suite for retries).

## 3. Response

Completed (`201`):

```json
{
  "analysis_id": "ANL-...",
  "status": "ok",
  "analysis": { ...analysis_schema.json... },
  "meta": {
    "provider": "recorded",
    "model": "model-b",
    "profile": "chart_open",
    "duration_ms": 1510,
    "tokens_in": 830,
    "tokens_out": 310,
    "created_at": "2026-12-09T18:03:00+00:00"
  }
}
```

Pending (`202`):

```json
{
  "analysis_id": "ANL-...",
  "status": "pending",
  "status_url": "/api/v1/analyses/ANL-..."
}
```

No suggestion (`201`, `status: "no_suggestion"`): the `analysis` object has `status: "no_suggestion"`, empty arrays, a `reason`, and a short `limitations`. This is a **successful response**, not a 5xx: the EMR should show "no AI suggestion available" and let the clinician continue.

## 4. Status codes

| Code | When |
|---|---|
| `201` | Completed (including `no_suggestion`) |
| `202` | Accepted, still running |
| `400` | Unknown `emr` or `profile` |
| `401` | Missing/invalid credentials |
| `409` | Same `Idempotency-Key`, different body |
| `422` | Payload fails the adapter's input validation |
| `503` | Service unavailable; `Retry-After` if known |

Provider failures become `no_suggestion`, not 5xx. A provider timeout is not an EMR outage.

## 5. Idempotency

- The EMR retries on network errors. Reusing the same `Idempotency-Key` with the same body must return the original analysis and must not create a second row.
- Same key + different body → `409`.
- Keys are scoped per tenant; store them uniquely.

## 6. Adapter boundary

```
POST payload
   │
   ▼
input adapter (native | fhir | cds-hooks)
   │  parse -> canonical Encounter
   ▼
core service (no EMR imports)
   │  provider interface -> raw model output
   │  validate -> source resolution -> safety guard
   ▼
output adapter (native | cds-hooks | fhir)
   │
   ▼
response envelope
```

- The core must not import `fhir`, `cds_hooks`, `frappe`, or any EMR-specific module.
- Input and output adapters are selected by configuration, not by editing the core.
- Adding a new EMR should be: write an adapter, add a config entry, add contract tests.

## 7. Profile → model policy (example)

| Profile | Use case | Provider/model | Latency budget |
|---|---|---|---|
| `chart_open` | Clinician opens the chart | small/fast open-weight model | < 3 s |
| `encounter_save` | Clinician saves the encounter | stronger model (recorded or live) | < 30 s (async) |
| `cheap` | Batch/offline review | cheapest approved model | best effort |
| `accurate` | Second opinion | strongest approved model | < 30 s (async) |

The mapping lives in server config, not in the request. The caller sees only the profile name and the resolved `meta.model`.

## 8. Security and PHI

- Bearer token per EMR/tenant; rotate keys; never log the token.
- Do not log raw encounter payloads or model prompts by default. Log `analysis_id`, `case_id`, status, durations, token counts, and error codes.
- If a cloud provider is used, the site must explicitly enable it. Record the provider/model in `meta` and in storage.
- Return only the minimum fields the EMR needs; do not echo the full encounter.

## 9. What is intentionally out of scope

- No UI, no authentication UI, no EMR-specific plugin, no FHIR server.
- No clinical validation of the model's advice; the service surfaces suggestions for a clinician.
- No write-back to the EMR in v1; the EMR decides whether and how to display the result.
