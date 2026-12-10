# ChartSignal interoperability mapping

| Canonical evidence path | Native fixture | FHIR R4 subset |
|---|---|---|
| `case_id`, `encounter.name` | Case and encounter identifiers | Encounter identifier in `urn:chartsignal:case-id`. The demo also recognizes `ENC-00xx` from the handout. |
| `patient.patient_id`, `patient.patient_name`, `patient.sex`, `patient.dob` | Patient fields copied through validation | Patient ID, first display name, administrative gender and birth date. Administrative gender is only the source label here. |
| `patient.allergies`, `patient.medical_history` | Explicit free text | Patient-linked AllergyIntolerance label plus reaction manifestations and Condition labels. The subset does not reason over clinical status, certainty or coded equivalence. |
| `patient.medication` | Documented regimen free text | Active MedicationRequest orders rendered as names and recorded instructions. This represents the order record, not evidence of use. |
| `patient.pregnancy` | Recorded eligibility details when supplied | No pregnancy mapping in this subset. |
| `vital_signs.*` | Current measurements, including explicit null weight | Final/amended/corrected Observations dated on the Encounter start day, by LOINC and expected UCUM units. The BP panel needs both components, represented as a pair internally for consumers that need it. |
| `previous_vital_signs[]` | Array order preserved | Earlier dated vitals grouped by calendar date, ascending. Conflicting same-day values require clarification. |
| `encounter.symptoms`, `encounter.encounter_date` | Encounter fields copied | Encounter reasonCode labels and period start date. CDS prefetch without Encounter leaves both fields absent. |
| `encounter.diagnosis`, `encounter.encounter_comment`, `encounter.practitioner` | Preserved as source assertions | No synthesized diagnosis, OCR, provider identity or note. |
| `encounter.drug_prescription[]` | Prescriptions keep original order and recorded free-text dose | MedicationRequest draft order/proposal/plan explicitly linked to the encounter. Existing active orders cannot be assumed to be new. Duration is left absent. |
| `encounter.lab_test_prescription[]`, `lab_tests[]` | Orders and results remain distinct. Explicit missing units and fasting status remain null. | Laboratory Observation name, scalar value, date and given unit/code in Bundle order. No order intent, fasting state or reference-range interpretation is inferred. |

FHIR selection uses a single patient and encounter with matching relative references. Unknown vital units are omitted and no numeric conversion occurs. Laboratory values retain their supplied magnitude and unit. A null evidence field resolves as present and missing. An absent field does not resolve. For native data, the canonical evidence view preserves the original dotted paths and zero-based indices. For FHIR and patient-view, paths refer to normalized values rather than raw Bundle positions. The supplied CASE-01 Bundle has no new enalapril order.

| Analysis field | Native rendering | CDS Hooks rendering |
|---|---|---|
| Considerations | Unconfirmed text and source list | Info card including evidence path list in the detail and source topic display. |
| Safety flags | Type, severity, text and sources | Critical, warning or info indicator by severity. |
| Missing information | Item and patient question | Info card with questions and review suggestions without resource actions. |
| Investigations, limitations and metadata | Structured analysis and envelope metadata | Available in the native envelope. |
| Abstention | Structured `no_suggestion` and reason | Informational card documenting an abstention, with no clinical action. |

For another EMR, start with the authenticated native endpoint or register a translator in the HTTP composition root and test field aliases, null behavior and evidence resolution against sample input. Keep the engine and stored envelope independent of the caller. Before relying on FHIR output traceability, add resource-ID provenance for each normalized element and conformance tests against the site's implementation guide.
