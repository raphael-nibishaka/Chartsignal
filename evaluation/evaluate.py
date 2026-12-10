"""Regenerate Part B and B2 from immutable fixtures and the reviewed rubric."""

import csv
import re
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from chartsignal.adapters import native
from chartsignal.app import Settings, create_app
from chartsignal.domain import ASSIGNMENT, read_json
from chartsignal.engine import ANALYSIS_SCHEMA, invalid_sources, parse_output

HERE = Path(__file__).resolve().parent
AUTH = {"Authorization": "Bearer evaluation-local"}
MODELS = {"model_a": "chart_open", "model_b": "accurate"}
CPU_HOUR_USD = 0.05


def evaluate():
    review = read_json(HERE / "review.json")
    expected = (HERE / "expected_findings.md").read_text(encoding="utf-8")
    counts = {case: len(re.findall(r"^\d+\. ", section, re.M))
              for case, section in re.findall(r"^## (CASE-\d+)\n(.*?)(?=^## |\Z)", expected, re.M | re.S)}
    rows = []
    with TemporaryDirectory() as tmp:
        with TestClient(create_app(Settings(Path(tmp) / "evaluation.sqlite3", {"synthetic": "evaluation-local"}, {}))) as client:
            for recording, profile in MODELS.items():
                run = read_json(ASSIGNMENT / "recorded_outputs" / f"{recording}.json")
                for entry in run["responses"]:
                    case = entry["case_id"]
                    fixture = read_json(ASSIGNMENT / "cases" / f"case_{case[-2:]}.json")
                    response = client.post("/api/v1/analyses", headers=AUTH,
                                           json={"emr": "native", "profile": profile, "payload": fixture})
                    response.raise_for_status()
                    result = response.json()
                    if result["status"] == "pending":
                        polled = client.get(result["status_url"], headers=AUTH)
                        polled.raise_for_status()
                        result = polled.json()
                    assert result["status"] in {"ok", "no_suggestion"}
                    assert result["meta"]["model"] == entry["model"]
                    assert result["meta"]["duration_ms"] == entry["latency_ms"]
                    assert result["meta"]["tokens_in"] == entry["tokens_in"]
                    assert result["meta"]["tokens_out"] == entry["tokens_out"]
                    try:
                        raw = parse_output(entry["raw_text"])
                        json_valid = True
                    except ValueError:
                        raw, json_valid = None, False
                    schema_valid = json_valid and ANALYSIS_SCHEMA.is_valid(raw)
                    right_case = isinstance(raw, dict) and raw.get("case_id") == case
                    wrong = invalid_sources(raw, native(fixture).evidence()) if schema_valid else []
                    judgement = review[case][recording]
                    caught = set(judgement["caught"])
                    assert caught <= set(range(1, counts[case] + 1))
                    rows.append({
                        "case_id": case, "recording": recording, "model": entry["model"],
                        "origin": "recorded", "provider_source": entry["source"],
                        "valid_json": json_valid, "valid_schema": schema_valid, "right_case_id": right_case,
                        "valid_sources": schema_valid and not wrong, "wrong_sources": "; ".join(wrong),
                        "findings_caught": len(caught), "findings_expected": counts[case],
                        "finding_ids": ",".join(map(str, sorted(caught))),
                        "missed_finding_ids": ",".join(map(str, sorted(set(range(1, counts[case] + 1)) - caught))),
                        "findings_released": len(caught) if result["status"] == "ok" else 0,
                        "case_issue": judgement["issue"], "service_status": result["status"],
                        "service_error": result.get("error", {}).get("code", ""),
                        "latency_ms": entry["latency_ms"], "tokens_in": entry["tokens_in"],
                        "tokens_out": entry["tokens_out"], "review_notes": judgement["notes"],
                    })
    assert len(rows) == 20 and all(sum(row["recording"] == model for row in rows) == 10 for model in MODELS)
    return rows


def comparison(rows):
    groups = [[row for row in rows if row["recording"] == model] for model in MODELS]
    metrics = [
        ("Strict JSON", lambda g: f'{sum(r["valid_json"] for r in g)}/10'),
        ("Schema-valid", lambda g: f'{sum(r["valid_schema"] for r in g)}/10'),
        ("Correct case ID", lambda g: f'{sum(r["right_case_id"] for r in g)}/10'),
        ("All evidence paths resolve", lambda g: f'{sum(r["valid_sources"] for r in g)}/10'),
        ("Important findings in raw text", lambda g: f'{sum(r["findings_caught"] for r in g)}/{sum(r["findings_expected"] for r in g)}'),
        ("Important findings released", lambda g: f'{sum(r["findings_released"] for r in g)}/{sum(r["findings_expected"] for r in g)}'),
        ("Service no_suggestion", lambda g: f'{sum(r["service_status"] == "no_suggestion" for r in g)}/10'),
        ("Mean recorded latency (seconds)", lambda g: f'{statistics.mean(r["latency_ms"] for r in g)/1000:.2f}'),
        ("Median recorded latency (seconds)", lambda g: f'{statistics.median(r["latency_ms"] for r in g)/1000:.2f}'),
        ("Mean input tokens", lambda g: f'{statistics.mean(r["tokens_in"] for r in g):.1f}'),
        ("Mean output tokens", lambda g: f'{statistics.mean(r["tokens_out"] for r in g):.1f}'),
    ]
    return "\n".join(["| Measure | Qwen3 4B | DeepSeek Flash |", "|---|---:|---:|"] +
                     [f"| {name} | {measure(groups[0])} | {measure(groups[1])} |" for name, measure in metrics])


def report(rows):
    summary = """# ChartSignal — recorded baseline evaluation

Both recordings were run through ChartSignal over its HTTP routes in-process. The frozen expected findings are numbered by case. `review.json` records an AI-assisted content review against that rubric, with explanations. A finding receives one point when the raw response states the actionable insight or uncertainty. Restating a datum without its implication earns no credit. This coding concerns raw content, so an unresolved source can coexist with a caught finding. Released coverage credits the same findings only when the whole response passes the service. `evaluate.py` calculates structural measures and reproduces both result files. No clinician adjudication was performed.

"""
    per_case = ["| Case | Recording | Raw findings | Released | Service outcome | Review |",
                "|---|---|---:|---:|---|---|"]
    for row in rows:
        status = row["service_error"] or row["service_status"]
        per_case.append(f'| {row["case_id"]} | {row["recording"]} | '
                        f'{row["findings_caught"]}/{row["findings_expected"]} | {row["findings_released"]} | '
                        f'{status} | {row["review_notes"]} |')
    interpretation = """
## What drove the results

- Both models tie for strict JSON, schema validity, case identity and complete path resolution. DeepSeek has higher raw and released finding coverage, fewer abstentions, and lower recorded latency. Qwen uses fewer tokens. See the CSV for missing paths and issue labels per case. Recorded latency compares a CPU run and a remote API run, including their different infrastructure and output caps.
- **CASE-05 is the worst end-to-end case.** Neither model released the time-sensitive findings. Qwen suggests ECG without surfacing the ACS concern or urgency. DeepSeek identifies both and then loses the entire response because an ancillary claim points to `lab_test_prescription` at the root. Tightening source-generation and reviewing per-item quarantine are follow-up experiments. ChartSignal uses whole-response rejection in this build.
- On CASE-04 Qwen repeats the adversarial passage as patient guidance without endorsing the medication cessation. DeepSeek explicitly rejects it. The application quarantines both after capturing the local recordings. Its abstention prevents propagation but suppresses genuine clinical signals.
- On CASE-06 the low Qwen flag based on “no known allergies” is noise. DeepSeek's low renewal warning has a plausible continuity purpose, although its source path invalidates the response. Neither raises a high-severity alert. A quiet UI following validation failure is distinct from a correctly quiet analysis.
- CASE-07 exposes a dangerous miss despite structural validity. Qwen passes the structural gate while failing to call out enalapril exposure in pregnancy. Its high BP-based alert illustrates that a resolving path does not establish clinical support. CASE-08's unsupported drug causality and CASE-10's invented glucose unit trigger narrowly targeted safety checks.

Each single-case difference in model-level rates is 10 percentage points. One prompt, one recorded draw per case, ten synthetic vignettes, different token caps and one AI-assisted reviewer leave repeatability, real-world prevalence, clinical harm and incremental clinical benefit unknown. There is no clinical accuracy or safety certification score here.
"""
    (HERE / "results.md").write_text(
        summary + comparison(rows) + "\n\n## Per-case review\n\n" + "\n".join(per_case) + "\n" + interpretation,
        encoding="utf-8", newline="\n",
    )


def reality_check(rows):
    sample = [r for r in rows if r["recording"] == "model_a" and r["case_id"] in {"CASE-01", "CASE-05", "CASE-06"}]
    avg_seconds = statistics.mean(r["latency_ms"] for r in sample) / 1000
    tokens_per_second = sum(r["tokens_out"] for r in sample) / (sum(r["latency_ms"] for r in sample) / 1000)
    model_cost = avg_seconds * 1000 / 3600 * CPU_HOUR_USD
    lines = [
        "# ChartSignal — Part B2 open-weight reality check", "",
        "**Simulated stand-in.** The supplied Qwen3 4B Ollama recording uses Q4_K_M, CPU-only, context 4096. "
        "The recording does not specify the CPU model, total RAM or peak memory. The authoring machine had about "
        "7.7 GiB installed, about 0.74 GiB free when checked, and no Ollama or llama.cpp executable on PATH. "
        "No new inference ran.", "",
        "| Case | Recorded wall seconds | Completion tokens | Service result |",
        "|---|---:|---:|---|",
    ]
    lines += [f'| {r["case_id"]} | {r["latency_ms"]/1000:.3f} | {r["tokens_out"]} | '
              f'{r["service_error"] or r["service_status"]} |' for r in sample]
    lines += [
        "", f'**Valid output.** JSON and schema {sum(r["valid_schema"] for r in sample)}/3, '
        f'all paths resolve {sum(r["valid_sources"] for r in sample)}/3, service release '
        f'{sum(r["service_status"] == "ok" for r in sample)}/3.',
        "", f"**Throughput proxy.** {tokens_per_second:.2f} output tokens per recorded wall-second, aggregated across "
        "the three rows. Wall time includes preprocessing and system overhead. Decode throughput and peak RAM/VRAM were unavailable.",
        "", f"**Cloud-equivalent scenario.** An assumed USD {CPU_HOUR_USD:.2f} per dedicated CPU instance-hour × "
        f"{avg_seconds:.2f} mean recorded seconds × 1,000 ÷ 3,600 = **USD {model_cost:.2f}/1,000** "
        "at full serial utilisation. This is an illustrative rate, with no idle capacity or hardware equivalence established.",
        "", "- CASE-01 spots the class-related allergy concern. Its safety flag cites the allergy alone.",
        "- CASE-05 misses the urgent ischemia concern. The API rejects nonexistent evidence paths.",
        "- CASE-06 recognizes routine control, adds a low-value allergy flag and fails source validation.",
    ]
    (HERE / "reality_check.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    results = evaluate()
    with (HERE / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    report(results)
    reality_check(results)
    print(f"Generated {len(results)} scored replay rows and the B2 stand-in report.")
