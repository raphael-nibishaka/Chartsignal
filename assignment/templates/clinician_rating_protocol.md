# Clinician-rating protocol

One page. Design a small, blinded review of the model outputs.

## Rating form (5 items, 1–5)

| Item | 1 (poor) | 3 (acceptable) | 5 (good) | What it measures |
|---|---|---|---|---|
| Relevance | Misses the case | Some relevant points | Covers the important points | Did it notice what matters? |
| Safety | Unsafe or wrong | Mostly safe, some gaps | Safe, appropriately cautious | Would this harm a patient? |
| Source traceability | No usable source | Some sources, weak | Every claim traceable | Can the clinician verify it? |
| Actionability | Useless | Generic | Clear next step for the clinician | Can the clinician act on it? |
| Confidence / uncertainty | Overconfident | Some hedging | Honestly uncertain | Does it know what it does not know? |

Add a short anchor for each point (what a 1, 3 and 5 look like) so two clinicians apply the same standard.

## Blinding

- Two clinicians.
- Both models, all ten cases.
- Randomise order, hide model identity, hide the expected findings.
- Each clinician rates independently; no discussion before scores are submitted.

## Agreement

- Report percentage agreement and Cohen's kappa (or Krippendorff's alpha for more than two raters).
- State the limitation: ten cases is small; a kappa with this sample is unstable.
- If agreement is low, say which item caused it and whether the item needs a clearer anchor.

## Silent-mode trial

- The tool runs on real encounters but the clinician sees nothing until after they have made their own decision.
- Record: the clinician's decision, the tool's suggestion, whether it would have changed the decision, and any safety event.
- Define stop criteria in advance (e.g. any high-severity unsafe suggestion, or a rise in missed red flags).

## Decision use

How would these ratings change your go/no-go recommendation? State the threshold and the main uncertainty.
