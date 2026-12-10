# ChartSignal submission status

The source, documentation and preserved assignment are ready for candidate review. This is a synthetic research prototype. Review the code and the provisional content annotations before submitting or presenting.

| Requirement | Status | Location and verification | Remaining limit |
|---|---|---|---|
| A1 canonical model, two inputs and two outputs | COMPLETE | `chartsignal/domain.py`, `adapters.py`, `documents/mapping.md`. Tests exercise native, a valid FHIR Bundle with a stub, and CDS Hooks cards. | FHIR R4 and patient-view prefetch are documented subsets. The supplied FHIR payload abstains under default replay because it differs from the recorded case. |
| A2 v1 API, authentication, profile policy and retry semantics | COMPLETE | `chartsignal/app.py`, `storage.py`. Tests cover tenant isolation, concurrent retries, profile overrides and poll. Live Uvicorn check validated returned envelopes against the supplied contract. | Generated OpenAPI and the additional tenant-conflict response are documented. Background jobs are process-local. |
| A3 recorded providers and audit metadata | COMPLETE | `chartsignal/engine.py`, `schema.sql`. Evaluation exercised both providers on all ten native fixtures and checked recorded metadata. | Replay latency and token use come from the supplied run. |
| A4 model validation and abstention | PARTIALLY COMPLETE | Strict JSON, schema, case ID, source resolution, selected safety checks and raw retention verified by tests. Both CASE-04 recordings are quarantined. | Path existence is weaker than semantic grounding. Pattern checks cannot detect every unsafe statement or hidden instruction. CASE-07 demonstrates a hazardous omission in an accepted replay. |
| A5 SQLite schema and audit trail | COMPLETE | `chartsignal/schema.sql`; restart, persistence, raw-text and race tests. Demo access logging disabled and local startup smoke logs checked. | Production retention, encryption, deletion and access audit are outside the prototype. |
| A6 automated verification | COMPLETE | 29 offline tests passed in a clean Python 3.13 virtual environment. All 38 provided files were compared byte-for-byte to the input ZIP. | Starlette emits a TestClient deprecation warning with HTTPX. No test failed. |
| A7–A8 reviewer view and setup | COMPLETE | `python -m chartsignal`, `README.md`, `documents/UI.md`. HTTP smoke check covered CASE-01, CASE-05, CASE-06 and CASE-07. Browser verification covered the walkthrough, expanded evidence and the replay comparison charts. | Local developer demo with one browser tested. |
| B pre-replay expectations and baseline comparison | COMPLETE | Git commit `f3bf158` captured expectations before raw response inspection. `python -m evaluation.evaluate` produced 20 rows and both reports reproducibly. | Content judgments are AI-assisted and unadjudicated. The plan and handout disclosed a few case themes. |
| B2 permitted open-weight stand-in | COMPLETE | `evaluation/reality_check.md` computes report from supplied local Qwen recordings for 01, 05 and 06. | No new live inference, decode throughput or peak memory measurements. |
| B3–B4 pilot decision and protocol | COMPLETE | `evaluation/pilot_decision.md` and `evaluation/clinician_rating_protocol.md` specify gates, costs, blinding and stop criteria. | Proposed study only. No clinician ratings or trial enrolment. |
| C safety and integration memo | COMPLETE | `documents/MEMO.md`; case-specific mitigations, data flow, controls and integration options. | No field validation or governance approval. |
| D optional discovery and hook | COMPLETE | Public `/cds-services` and authenticated `/cds-services/ai-cdss`. Discovery and hook tested against synthetic input. | Prefetch only. Native JSON remains the complete result. |
| Documentation and submission | COMPLETE | `README.md` indexes `documents/`, `evaluation/`, schema and handout. The delivery ZIP carries a Git bundle. | External submission and applicant sign-off are pending. |

**Weakest part.** Whole-response abstention and syntax-based validation leave the system unable to deliver reliable time-sensitive coverage. Clinical reasoning is assessed against an AI-assisted rubric with no independent reviewer. This qualifies the pilot recommendation.

**Worst case.** CASE-05. Qwen failed to identify the time-sensitive cardiac concern. DeepSeek identified it but introduced an invalid source on another flag, so the system delivered no suggestion. The encounter's existing escalation pathway has to remain available.

## Oral interview

1. **Why freeze expectations before opening the recordings?** It reduces hindsight bias. The expected findings are traceable to synthetic inputs and the Git commit preserves the sequence. The handout had already described some cases.
2. **Why can't the FHIR example replay native CASE-01?** It omits the enalapril order and differs in other context. The case identifier alone is insufficient evidence. A stub verifies normalized FHIR evidence can drive a valid response.
3. **What happens on a retry during inference?** A unique tenant-and-key constraint reserves one ID. The same body returns the existing ID and either pending or completed state. A different valid body returns a conflict.
4. **What does source validation prove?** The cited field exists. It says little about entailment, currency or whether the important signal was missed. CASE-07 shows this failure mode. An easy live change is a source-path regression test.
5. **What evidence would justify deployment?** Start with independently blinded clinician ratings and pre-agreed regression gates. If cleared, a governed silent-mode trial would quantify misses, false alarms, delay and abstentions before anyone can act on output.

Run `python -m chartsignal`, show CASE-01's allergy and evidence, show CASE-07's pregnancy evidence, then show the CASE-05 abstention and raw JSON. Run `python -m evaluation.evaluate` to demonstrate the reproducible comparison and explain CASE-05.
