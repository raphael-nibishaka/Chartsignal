# Raphaell’s ChartSignal reviewer guide

Run `python -m chartsignal` from the project root after installation. Open the loopback address printed by Uvicorn. Use **Panel walkthrough** for the first three cases below, or select any case and a named profile. Each profile option shows its resolved replay model. The rendering calls the same adapter, validation and persistence pipeline as the API.

1. Select **CASE-01 · chart_open**. Show the high-severity allergy flag, then expand `patient.allergies` to read what the record documents. The weaker prescription grounding in this replay is described in the evaluation.
2. Select **CASE-07 · accurate**. Expand the pregnancy and prescription sources together to show a cross-field check. Point out the unconfirmed framing and the clinician's role.
3. Select **CASE-05 · accurate**. The case abstains when even one evidence path is broken. Go to **Show raw JSON response** to inspect the structured reason and original-run model metadata. The toggle displays the public response. The SQLite audit keeps the original model text separately.
4. Select **CASE-06 · cheap** to contrast a quiet case with a rejected result. The normal case merits no alarm, while this replay actually contained an invalid source. The view communicates which happened.
5. Open **Replay evaluation** to compare JSON schema validity, resolving source paths and responses released across the 20 recorded responses. The bars are generated from `evaluation/results.csv`. The clinical review and grading rationale are in `evaluation/results.md`.

The result card shows the resolved provider, model, profile, original-run latency and token counts. The original-run time is the recording's inference wall time. The demo replays it immediately. The recorded encounter shows the supplied symptoms, blood pressure, pulse and oxygen saturation where available. Safety flags and their evidence appear ahead of the expandable model summary. Each Source control expands the underlying encounter field. Withheld results show their reason and limitations without showing a rejected model summary.

Before clinical use, have clinicians test the language, alert placement and accessibility. Integrate chart-level acknowledgement and present resource provenance. Keep the demo local and limited to synthetic replay.
