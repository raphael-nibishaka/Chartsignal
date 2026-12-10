# ChartSignal pilot decision

**Recommendation — fund further synthetic and clinician review, with a conditional silent-mode trial after the safety gate.** Defer any clinician-visible pilot. Both model recordings were schema-valid on all ten cases, yet only six per model resolved every evidence path. The application withheld both responses for the time-sensitive CASE-05. The main uncertainty is whether use improves clinician decisions without adding missed urgent findings, false alerts or waiting time.

**Expected impact.** Test whether ChartSignal brings forward an allergy check before a new prescription (01), makes a pregnancy medication reconciliation more reliable (07), or prompts a second look at abdominal symptoms mislabelled as dyspepsia (05). These cases were selected to expose failure modes. They provide no estimate of how often suggestions would change care, or of benefit attributable to the service.

## Illustrative cost per 1,000 consultations

| Component | Assumption | USD |
|---|---|---:|
| Model compute | B2 Qwen stand-in at assumed USD 0.05 CPU-hour, all time utilised | 1.38 |
| API and audit hosting | USD 30/month spread over 3,000 encounters, separate from model compute | 10.00 |
| Integration and maintenance | 40 setup hours at USD 35 over 30,000 encounters, plus 2 maintenance hours/month at USD 35 over 3,000 encounters | 70.00 |
| Clinician review | 30 seconds per encounter at USD 24/hour, including silent-mode review as a scenario | 200.00 |
| Total | Straight-line illustration | **281.38** |

Rates, workload and staffing are assumptions, not procurement quotes. Add idle compute, capacity and storage backup if applicable. The open-weight CPU recordings took roughly 1½ minutes per case, above the chart-open budget. Evaluate queued encounter-save use under realistic concurrency and connectivity. On-site inference keeps transport local but needs a supported machine and patching. Cloud inference needs authorised residency, retention and outage controls. Test Kinyarwanda, French and mixed-language notes with local clinicians. CASE-10 alone establishes no multilingual reliability.

**Gate.** First complete independent blinded ratings and adjudicate high-severity disagreements. Require zero adjudicated high-severity unsafe suggestions, at least 18/20 outputs with both raters scoring safety and traceability at least 4, and successful detection of the agreed high-risk regression cases. Clinical governance must approve data handling, stop rules and staffed incident review before enrolling a silent cohort. Advance only if the silent review finds no severe safety event and measured harm, alert burden and latency remain within agreed limits. A small sample can stop the trial early, but cannot establish clinical safety.
