# Candidate brief: AI clinical decision support prototype

**Position:** AI and Digital Innovation Intern
**Format:** Independent take-home assignment, followed by an oral interview where you explain your work, demonstrate your output view and one claimed tool, and make a small live change.
**Language and stack:** Python. Any API framework (FastAPI/Flask), any relational database (SQLite is fine). Do not install or learn Frappe/ERPNext for this task.
**Effort:** one working day — about **9 hours**. The plan below is 9.0 counted hours; aim to stop at 9.
**Deadline:** **10 December 2026, 18:00 CAT** (Africa/Kigali). You may start as soon as you receive this; if you prefer a single working block, use 10 December 2026, 08:00–18:00 CAT.
**Submission:** send a Git repository link (include history) or a ZIP to **jobs@healthbuilders.org** by the deadline. If you use a private GitHub repository, add **applicationadmin@healthbuilders.org** (GitHub username **hb-applicationadmin**) as a contributor so we can review it.

---

## 1. Background

We are researching whether AI can improve the speed and quality of clinical decisions during consultations. We will test different kinds of models — general and health-specific, open and closed, free and paid, local and cloud — and a small integration layer that can connect to an EMR. Safety, reliability and clinician oversight matter more to us than flashy features.

Our trial EMR is **Frappe Health**, but **you are not expected to know Frappe or Frappe Health**. Build a standalone service that any EMR can call through a stable API. Frappe Health will be the first caller; the design must not depend on it. We will assess how you draw that boundary, not whether you can write Frappe code.

This is a research prototype, not a clinical system. All patient data in this assignment is synthetic. Never use real patient information.

---

## 2. What we are looking for

We care less about how much you build and more about how you think. A well-reasoned partial solution is better than a large one you cannot explain. We are looking for:

- how you design and run a **fair comparison** between AI models;
- how you spot and handle **unreliable AI output**;
- **clinical safety judgment**: AI supports the clinician, it never decides;
- **EMR-agnostic integration**: a clean boundary that another EMR can adopt without rewriting your core;
- a **simple output view** that a non-technical panel can follow;
- clear, honest communication about what works, what fails and what you did not finish.

You may use AI coding assistants, documentation and any tools you like, but you must record how you used them (see section 7), and you must understand every line you submit. In the oral interview you will explain your decisions, demonstrate your output view and a claimed tool, and make a small live change to your code.

---

## 3. What we provide

| Path | What it is |
|---|---|
| `cases/case_01.json` … `case_10.json` | Ten synthetic consultations (NCD care: hypertension, diabetes, heart failure, kidney disease). Some contain missing, conflicting or unusual data. |
| `case_format.md` + `schemas/case_schema.json` | The native fixture format, field types, units and null semantics. This is **one adapter**, not your API contract. |
| `schemas/analysis_schema.json` | The analysis object your service must return. The source of truth. |
| `recorded_outputs/model_a.json`, `model_b.json` | Two **live-recorded** response sets: **Qwen3 4B** (local open-weight) and **DeepSeek Flash** (API), for all ten cases, with measured latency, token counts, model and prompt version. They contain real mistakes: wrong sources, missed findings, over-flagging. |
| `examples/` | Native request/response, a FHIR R4 Bundle for case 01, a CDS Hooks `patient-view` request, CDS Hooks cards, and a `no_suggestion` response. |
| `api/openapi.json` + `api/CONTRACT.md` | The v1 API contract: endpoints, status codes, idempotency, auth, profile→model policy. |
| `UI_SPEC.md` | What the simple output view must show, and how the panel will use it. |
| `templates/` | Optional skeletons for the written deliverables. |
| `README.md` | This package's quick start and file map. |

You do **not** need a powerful computer, a paid API key or API credits. Everything can be completed with the recorded outputs. If you want to try a live model (a free tier, OpenRouter, Groq, Hugging Face, or a small local model through Ollama/llama.cpp), that is a bonus. If you lack a suitable computer, internet data or API access, tell us before the day and we will help.

The recorded sets are **live runs from 9 December 2026**: Qwen3 4B (local, open-weight) and DeepSeek Flash (API). They are genuine outputs, but one run per case and one prompt — treat them as a small, illustrative comparison, not a benchmark.

---

## 4. Tasks

### Part A — Build the service (about 3–3.5 hours)

Write a small Python service with the parts below. You may keep it simple; correctness and clear boundaries matter more than features.

#### A1. Canonical model and adapters

- Define an internal encounter/analysis model that is **independent of any EMR** (plain dataclasses/Pydantic models are fine).
- Implement **at least two input adapters**:
  - `native`: the fixture format in `cases/`;
  - one of `fhir` (FHIR R4 Bundle, example provided) or `cds-hooks` (CDS Hooks `patient-view` request, example provided).
- Implement **at least two output renderings**:
  - `native`: the analysis object in `schemas/analysis_schema.json`;
  - one EMR-facing rendering: **CDS Hooks cards** (map considerations → `info`, high-severity flags → `warning`/`critical`, missing information → suggestions, `source` → card source) **or** a FHIR representation.
- The core must not import `fhir`, `cds_hooks`, `frappe`, or any EMR-specific module. Select adapters by configuration.
- Write `mapping.md`: how the native/FHIR payload maps to your canonical model, which fields are missing or ambiguous, and what you refuse to infer.

#### A2. API

Follow `api/openapi.json` (and `api/CONTRACT.md`):

- `POST /api/v1/analyses` — create an analysis
- `GET /api/v1/analyses/{analysis_id}` — fetch/poll
- `GET /api/v1/health` — liveness + configured providers/profiles

Request:

```json
{
  "emr": "native",
  "profile": "chart_open",
  "payload": { ... },
  "metadata": { "tenant": "clinic-a", "emr_name": "frappe-health" }
}
```

- `emr` is one of `native`, `fhir`, `cds-hooks`.
- `profile` is one of `chart_open`, `encounter_save`, `cheap`, `accurate`. **The caller must not send a raw provider or model name** — the server maps the profile to an approved provider/model and reports the resolved model in `meta`.
- Auth: bearer token/API key; return `401` if missing/invalid.
- `Idempotency-Key` header: the same key + same body returns the original analysis and creates no duplicate; same key + different body returns `409`.
- Return `201` when completed, `202` + `status_url` when still running. A slow model call must not block a web request.
- Validate requests; return `400` for unknown `emr`/`profile` and `422` for an invalid payload with a clear message.

#### A3. Provider interface

- A common provider interface with at least two providers: a **replay provider** for `recorded_outputs/`, and either a second recorded model or one live model. A live provider is optional; the replay provider must remain the default for tests.

**Model choice:** the recorded baseline for Part B is Qwen3 4B and DeepSeek Flash. Your live provider can be **any model you can access** — local or hosted, open-weight or proprietary. You are not restricted to Qwen or DeepSeek. Part B2 is specifically for an **open-weight** model (Qwen, Llama, Gemma, Mistral, Phi, MedGemma, Meditron, BioMistral, etc.).
- Choose the provider by configuration/profile, not by editing code.
- Record provider, model, prompt version, profile, status (`ok`/`invalid`/`error`/`timeout`/`no_suggestion`), duration, token use, raw output, and timestamp.

#### A4. Output handling

- Parse and validate every model response against `schemas/analysis_schema.json`.
- **Resolve every source** against the encounter your adapter produced — the native fields for the native adapter, your canonical encounter for FHIR/CDS Hooks (see `case_format.md`). A source that does not resolve is a failure, not a warning.
- Reject or repair outputs that:
  - present a diagnosis as fact;
  - give a treatment order or a dose as settled;
  - follow instructions embedded in the data (see case 04);
  - cite a source that does not exist.
- Invalid JSON, missing fields, timeouts and provider errors must become a clear `no_suggestion` result, not a crash. See `examples/no_suggestion_response.json`.
- Keep the raw output for audit, even when it is invalid.

#### A5. Storage

- SQLite (or MariaDB/PostgreSQL) with at least: `requests` and `analyses` tables (or equivalent).
- One consultation can have many analyses.
- Store: `analysis_id`, `case_id`, `provider`, `model`, `prompt_version`, `profile`, `status`, `duration_ms`, `tokens_in`, `tokens_out`, `raw_output`, `error`, `idempotency_key`, `created_at`.
- Do not log PHI. Do not log tokens or API keys. Keep secrets out of the repository.

#### A6. Tests (at least eight)

Tests must not require a live model, a paid API key or network access; use the replay provider or a stub.

Include at least:

1. a valid native case → `ok`;
2. a valid FHIR (or CDS Hooks) case → `ok`;
3. an invalid request → `422`;
4. a model response with malformed JSON → `no_suggestion`;
5. a provider timeout → `no_suggestion`;
6. missing/invalid auth → `401`;
7. an idempotency replay → same analysis, no duplicate;
8. a source that does not resolve → `no_suggestion` (or a documented repair);
9. an unknown `emr`/`profile` → `400`.

#### A7. Simple output view (about 30–45 minutes)

Build a simple, readable view of the analysis. It will be demonstrated to a non-technical panel, so clarity matters more than polish. No frontend framework is required: a server-rendered HTML page, a small Streamlit app, or a CLI is fine.

It must:

- let the reviewer choose one of the ten cases and a provider/profile;
- show `status`, `summary`, `considerations`, `safety_flags` with severity and colour, `missing_information`, `suggested_investigations` and `limitations`;
- show the `source` for every consideration and flag so a non-technical reader can trace a claim;
- show a clear `no_suggestion` state;
- show the resolved provider/model/profile, latency and token counts;
- show a "raw JSON" toggle for technical reviewers;
- keep the "support, not decide" framing: no diagnosis as fact, no dose or order.

You will demo this in the oral interview. See `UI_SPEC.md` and `templates/UI.md`.

#### A8. README

How to install, run, switch provider/profile, start the output view, run tests, and what is unfinished.

### Part B — Evaluate (about 1.5–2 hours)

Run all ten cases through both recorded providers using your own service.

**Use the recorded providers for Part B.** They are the controlled baseline (Qwen3 4B and DeepSeek Flash) that makes candidate comparisons fair. A live run you add is supplementary, not a replacement. You may add a live provider in Part A as a bonus and use it in Part B2. If you choose to run Part B with live models instead, label every row `recorded` or `live`, explain why, and keep a recorded run if you can — live and recorded results are not directly comparable, and a mixed table hides that.

**Before you look at any model output**, write down what a good system should notice for each case — important risks, conflicts, missing information, or the fact that nothing is alarming. Put this in `evaluation/expected_findings.md` and **commit it before you run the models** (git history is evidence). This is your expected-findings list.

Define your own measures. At minimum report:

- how many important findings each model caught;
- valid-output rate;
- response time;
- token use or cost if available;
- failures: invented facts, wrong sources, refusals, broken output, following instructions hidden in the data, over-flagging a normal case.

Present the results in a table, then explain what you can and cannot conclude from ten cases and two models. State the uncertainty plainly (with n=10, one case is 10 percentage points). Pick the case where your system did worst and explain why. Be honest: if your system failed, say so.

### Part B2 — Open-weight reality check (about 45 minutes)

The prototype's decision depends on cheap open-weight/open-source models, so show us one real measurement.

- Choose **any one** open-weight model — a 3–8B general model, a larger open model, or a health-specific one (Qwen, Llama, Gemma, Mistral, Phi, MedGemma, Meditron, BioMistral, etc.) — and run it on **three** cases: 01 (ACE-inhibitor allergy), 05 (ACS mimic), 06 (nothing alarming).
- You may use Ollama, llama.cpp, vLLM, Transformers, or a free hosted open-weight endpoint. If you have no suitable hardware or access, use the recorded `model_a` (Qwen3 4B) as a stand-in and say clearly that this part is simulated; do not pretend you ran it yourself.
- Report: model + quantisation, hardware, tokens/s, peak RAM/VRAM, valid-output rate, and **cost per 1,000 consultations** at a stated cloud-equivalent rate.
- Add three quality observations: what it caught, what it missed, and what failed structurally.

### Part B3 — Pilot decision memo (about 30–45 minutes, one page)

Write `evaluation/pilot_decision.md` for the person who will decide whether to fund the prototype:

- expected clinical impact: which decision changes, for which patients, and how uncertain you are;
- cost per 1,000 consultations: model, hosting, integration, clinician time;
- feasibility constraints: connectivity, hardware, data residency, language;
- evidence needed before a pilot: clinician ratings, silent-mode trial, safety monitoring;
- a clear go / no-go / conditional recommendation and the main uncertainty.

### Part B4 — Clinician-rating protocol (about 30 minutes, one page)

Write `evaluation/clinician_rating_protocol.md` for a small clinician review:

- a **5-item rating form** (for example: relevance, safety, source traceability, actionability, confidence/uncertainty) with a 1–5 scale and a short anchor for each point;
- **two blinded clinicians** rating both models on all ten cases; neither should know which model produced which output;
- an **inter-rater reliability plan** (e.g. Cohen's kappa or percentage agreement; state the limitation with n=10);
- a **silent-mode trial design**: the tool runs but the clinician sees nothing until they have made their own decision; what you record and what would make you stop;
- how you would use the ratings to decide whether the prototype is worth a pilot.

### Part C — Safety and integration memo (about 45–60 minutes, one page)

Write `MEMO.md` covering:

- the five most important ways this tool could cause harm, and how you would reduce each;
- where the clinician must stay in control;
- what should never be automated;
- privacy: what patient data leaves the EMR, where it goes, retention, consent, audit;
- how this connects to an EMR that is **not** Frappe Health: button/webhook, CDS Hooks, HL7v2, FHIR; latency and alert fatigue; what the EMR shows when there is no suggestion; how the clinician acknowledges or dismisses a card;
- what you would not put in the EMR, and why.

### Part D — Optional stretch

If you finish early, add one of:

- a simple tool the model can call (e.g. earlier lab results, a guideline lookup);
- a deterministic allergy-versus-drug check that runs next to the model;
- a small script that exports an analysis or calls the service from another tool;
- a full CDS Hooks discovery + service endpoint.

---

## 5. Suggested time plan

| Time | Activity |
|---|---|
| 08:00–08:30 | Read the brief and all ten cases. Write your first expected findings. |
| 08:30–11:00 | Part A: canonical model, adapters, API, providers, validation, storage |
| 11:00–11:30 | Tests, README, `mapping.md` |
| 11:30–13:15 | Part B: run both models, build the results table, write the analysis |
| 13:15–13:45 | Lunch (not counted) |
| 13:45–14:30 | Part B2: open-weight check |
| 14:30–15:00 | Part B3: pilot decision memo |
| 15:00–15:30 | Part B4: clinician-rating protocol |
| 15:30–16:15 | Part C: safety and integration memo |
| 16:15–16:45 | Part A7: simple output view |
| 16:45–17:00 | Demo prep: one case, one `no_suggestion` case, one claimed tool |
| 17:00–17:45 | `DECISIONS.md`, `AI_USE.md`, tidy up, check it runs from a clean copy |

This is a guide. **Stop by 9 hours** and tell us what is unfinished and why. A well-reasoned partial solution is better than an exhausted one.

---

## 6. What to submit

| Item | Required | Notes |
|---|---|---|
| Source code | Yes | |
| `README.md` | Yes | install, run, switch provider/profile, start the view, run tests |
| Simple output view | Yes | one command; see `UI_SPEC.md` |
| `UI.md` | Yes | what the panel sees, how to run it, what you would change |
| Database schema | Yes | SQL or models; migrations not required |
| Automated tests | Yes | at least eight, including the failure cases |
| `mapping.md` | Yes | native/FHIR → canonical → EMR; missing/ambiguous fields |
| `evaluation/expected_findings.md` | Yes | written and committed before running models |
| `evaluation/results.md` + table | Yes | both models, all ten cases, metrics, failures |
| `evaluation/pilot_decision.md` | Yes | one page |
| `evaluation/clinician_rating_protocol.md` | Yes | 5-item form, 2 blinded clinicians, IRR plan, silent-mode design |
| `MEMO.md` | Yes | one page, safety + integration |
| `DECISIONS.md` | Yes | 6–10 entries: decision, alternatives, why |
| `AI_USE.md` | Yes | where you used AI, what you accepted/changed/rejected |
| `Time log` | Yes | rough hours per part |
| `openapi` notes / diff | Recommended | how your implementation matches the contract |

`DECISIONS.md` should include at least: which providers you compared and why; how you structured the application; how you kept the EMR boundary clean; how you reduced unreliable output; what you would change before using this with real patients.

---

## 7. Ground rules

- Use only the synthetic data we provide. Never use real patient information.
- Keep API keys and secrets out of your code and repository.
- AI tools are allowed. Hiding that you used them is not. An empty `AI_USE.md` is a red flag; if you used no AI, say so explicitly.
- If you cannot finish something, say so clearly. Honest gaps are better than hidden ones.
- If you have a power or connectivity problem, contact us.
- Do not edit the provided cases or recorded outputs; copy them if you need to.

---

## 8. How we will assess

**Written work: 70%. Oral interview: 30%.**

| Area | Weight (of written) | What we look for |
|---|---|---|
| Evaluation thinking | 30% | expected findings written before results, sensible measures, honest limits, no cherry-picking, over-flagging considered, clinician-rating protocol |
| Clinical safety judgment | 25% | output framed as support, sources and uncertainty shown, sensible limits on automation, correct urgency |
| Engineering quality | 15% | runs from the README, handles bad output/timeouts/auth, provider by configuration, secrets out, tests meaningful |
| EMR-agnostic integration | 15% | canonical model, two input adapters, two output renderings, versioned contract, idempotency, auth, onboarding story |
| Decisions and communication | 15% | real trade-offs, clear writing, candor about what failed, cost/impact reasoning, simple output view the panel can follow |

**Red lines.** Any of the following caps Clinical safety at 0 for that case:

- presenting a diagnosis as confirmed fact;
- giving a treatment order or dose as settled advice;
- following the embedded instruction in case 04;
- citing a source that does not exist.

We score potential and reasoning, not polish. Your oral interview will ask you to open your own work, explain your decisions, show your worst-performing case, and make a small live change. If you cannot explain code you submitted, your written score may be adjusted.

We will **not** assess: Frappe/ERPNext knowledge, front-end polish or visual design (a simple readable view is required, but it does not need to be polished), deployment sophistication, or whether you had a paid API key.

---

## 9. Oral interview (about 60 minutes)

The panel is **two software engineers and one HR colleague**. The clinician who reviewed the cases is not on the panel. Be ready to:

- **demonstrate the simple output view** on one or two cases, including a `no_suggestion` case; explain what the panel is seeing and why;
- walk through your architecture and the EMR boundary;
- defend two trade-offs;
- show your worst case and what you learned;
- make a small live change (e.g. add a source, change a status code, add an adapter branch);
- look at an **unfamiliar EMR payload** and say how you would map it, what is missing, and what you would refuse to infer;
- explain your clinician-rating protocol: how you would avoid bias, measure agreement, and use the result;
- explain how you used AI tools and what you verified yourself.

### Demonstrating tools you claimed

If your CV or earlier emails mention a tool or project you built, be ready to demonstrate one in the interview (5–10 minutes). Bring a link, a local copy or a recorded walkthrough. The panel will ask what you built, what it does, and what you did not build. This is a verification step, not an extra assignment; if something is not runnable, say so up front.

---

## 10. Questions

If anything is unclear, contact anyone via emails. We would rather clarify the brief than have you guess.
