# ChartSignal API notes

- The preserved `assignment/api/openapi.json` defines the target API. FastAPI serves generated endpoint documentation at `/docs`. Generated schemas are not byte-identical to the handout and do not enumerate every application-level response.
- Authenticated native POST uses `201` for a completed result or `202` with a relative polling URL. GET returns the current pending or completed envelope with `200`. Unavailable or invalid provider results are completed results with the schema's `no_suggestion` state.
- `profile` and `emr` are strings at transport validation so unknown names receive the specified `400`. Invalid adapter input receives `422`. Caller-supplied tenant metadata disagreeing with credentials receives an additional `403`. SQLite operational errors return `503` with retry guidance.
- The API derives the tenant from the key, checks tenant ownership on reads, and uses a unique tenant–key pair plus a canonical JSON digest for retries. A matching request reuses its original analysis ID even after a server restart. The prototype starts one worker and uses its local disk.
- Public health lists the configured providers and profile names. Authenticated profiles returns descriptions and resolved models. The optional patient-view endpoint uses prefetch only and responds with cards. No FHIR server callback or write-back is implemented.
- Duration and token counters on replay describe the external recording. Actual local replay runs without adding recorded delay.
