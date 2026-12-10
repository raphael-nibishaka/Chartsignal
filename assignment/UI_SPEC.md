# Simple output view — spec

You will demonstrate this view to a mixed panel, including non-technical colleagues. It does not need to be polished; it must be **readable in about two minutes**.

## What it must do

- Start with **one command** (or a URL printed by your service). Document it in `README.md`.
- Let the reviewer choose any of the ten cases.
- Let the reviewer choose a provider/profile (at least the recorded baseline and, if you added one, your live provider).
- Show the resolved **provider, model, profile, latency and token counts**.
- Show the analysis in plain language:
  - `status` and `summary`;
  - `considerations` — each with its `source`;
  - `safety_flags` — severity with a clear visual cue (colour/icon) and its `source`;
  - `missing_information` — the item and the question for the patient;
  - `suggested_investigations` — clearly framed as "for the clinician to consider";
  - `limitations` — what cannot be known from the record.
- Show the **source** of every consideration and flag in a way a non-technical reader can trace (e.g. a chip "patient.allergies" that reveals the underlying text).
- Show a clear **`no_suggestion`** state: "No AI suggestion available", the reason, and no alarming content.
- Offer a **raw JSON** toggle for technical reviewers.
- Keep the "support, not decide" framing: no diagnosis as fact, no dose or order. The view must not look like an order set.

## Non-goals

No design system, no mobile layout, no production authentication, no EMR write-back. A server-rendered page, a small Streamlit app, or a terminal view is acceptable.

## Suggested layout

```
┌─────────────────────────────────────────────────────────────┐
│ Case: [CASE-05 ▼]   Profile: [chart_open ▼]   Provider: ... │
│ Status: OK / NO SUGGESTION        Model: ...  Tokens: ...   │
├─────────────────────────────────────────────────────────────┤
│ SUMMARY                                                     │
│ ...                                                         │
├─────────────────────────────────────────────────────────────┤
│ SAFETY FLAGS                                                │
│ [HIGH] red text .......................... source: ...      │
│ [MED]  amber text ........................ source: ...      │
├─────────────────────────────────────────────────────────────┤
│ CONSIDERATIONS (unconfirmed)                                │
│ • text ................................... source: ...      │
├─────────────────────────────────────────────────────────────┤
│ MISSING INFORMATION                                         │
│ • item — "question for the patient"                         │
├─────────────────────────────────────────────────────────────┤
│ FOR THE CLINICIAN TO CONSIDER (not orders)                  │
│ • ...                                                       │
├─────────────────────────────────────────────────────────────┤
│ LIMITATIONS                                                 │
│ ...                                                         │
│ [Show raw JSON]                                             │
└─────────────────────────────────────────────────────────────┘
```

## Acceptance checklist

- [ ] One command starts it; it works offline with the recorded outputs.
- [ ] All ten cases can be selected.
- [ ] A `no_suggestion` case renders clearly and safely.
- [ ] Safety flag severity is visually obvious (not colour alone).
- [ ] Every consideration and flag shows a source.
- [ ] The view never presents a diagnosis as fact or a dose/order.
- [ ] Raw JSON is available but not the default.
- [ ] `UI.md` explains what the panel sees and what you would change for clinicians.
