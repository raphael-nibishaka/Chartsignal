"""Offline reviewer view with escaped model and case content."""

import csv
import json
from html import escape
from pathlib import Path
from urllib.parse import urlencode

from .domain import ROOT, resolve

STYLE = Path(__file__).with_name("reviewer.css").read_text(encoding="utf-8")
WALKTHROUGH = (
    ("CASE-01", "chart_open", "Allergy and prescribing"),
    ("CASE-07", "accurate", "Medication in pregnancy"),
    ("CASE-05", "accurate", "Evidence failure"),
)


def walkthrough_links(case: str | None, profile: str) -> str:
    links = []
    for case_id, routing, title in WALKTHROUGH:
        query = escape(urlencode({"case": case_id, "profile": routing}))
        current = ' aria-current="page"' if (case_id, routing) == (case, profile) else ""
        links.append(
            f'<li><a href="/?{query}"{current}><span class="case-id">{case_id}</span>'
            f'<strong>{title}</strong></a></li>'
        )
    return "".join(links)


def page(title: str, path: str, skip: str, body: str) -> str:
    def nav(href: str, label: str) -> str:
        current = ' aria-current="page"' if href == path else ""
        return f'<a href="{href}"{current}>{label}</a>'

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{title} · ChartSignal</title>
<style>{STYLE}</style></head><body>
<a class="skip" href="#{skip}">Skip to content</a>
<header class="masthead"><div><a class="wordmark" href="/">ChartSignal</a>
<nav class="tabs" aria-label="Main">{nav("/", "Case review")}{nav("/evaluation", "Replay evaluation")}</nav>
</div></header>
<main>{body}</main></body></html>"""


def case_context(fixture: dict) -> str:
    signs = fixture["vital_signs"]
    symptoms = escape(fixture["encounter"]["symptoms"])
    facts = [("Blood pressure", f'{signs["bp"]} mmHg'), ("Pulse", f'{signs["pulse"]} bpm')]
    if "spo2_percent" in signs:
        facts.append(("SpO₂", f'{signs["spo2_percent"]}%'))
    values = "".join(f'<div><dt>{label}</dt><dd>{escape(value)}</dd></div>' for label, value in facts)
    return (f'<section class="case-context" aria-label="Recorded encounter">'
            f'<h3>Recorded encounter</h3><p>{symptoms}</p><dl>{values}</dl></section>')


def evaluation_view() -> str:
    source = ROOT / "evaluation" / "results.csv"
    if not source.is_file():
        return page("Replay evaluation", "/evaluation", "evaluation-content",
                    '<h1 id="evaluation-content">Replay evaluation</h1>'
                    '<p>Run <code>python -m evaluation.evaluate</code> to generate the report.</p>')

    with source.open(encoding="utf-8", newline="") as report:
        groups: dict[str, list[dict]] = {}
        for row in csv.DictReader(report):
            groups.setdefault(row["model"], []).append(row)
    charts = []
    measures = (
        ("Schema-valid responses", "valid_schema", "True"),
        ("All cited source paths resolved", "valid_sources", "True"),
        ("Responses released by the service", "service_status", "ok"),
    )
    for label, key, passed_value in measures:
        bars = []
        for model, rows in groups.items():
            passed = sum(row[key] == passed_value for row in rows)
            total = len(rows)
            bars.append(
                f'<div class="bar-row"><label>{escape(model)}'
                f'<meter max="{total}" value="{passed}">{passed}/{total}</meter></label>'
                f'<span aria-hidden="true">{passed}/{total}</span></div>'
            )
        charts.append(f'<section class="chart"><h2>{label}</h2>{"".join(bars)}</section>')
    return page("Replay evaluation", "/evaluation", "evaluation-content",
                '<header class="intro"><h1 id="evaluation-content">Replay evaluation</h1>'
                f'<p>{sum(map(len, groups.values()))} recorded responses across two models. '
                'A released response passed the prototype’s checks. Clinical quality requires separate review.</p></header>'
                f'<div class="chart-grid">{"".join(charts)}</div>'
                '<p class="report-note">Source <code>evaluation/results.csv</code> · '
                'See <code>evaluation/results.md</code> for the case-by-case review.</p>')


def show(fixtures: dict, profiles: list[dict], case: str | None, profile: str, result: dict | None):
    def option(value: str, label: str, selected: str | None):
        return f'<option value="{escape(value)}" {"selected" if value == selected else ""}>{escape(label)}</option>'

    cases = "".join(option(key, key, case) for key in fixtures)
    choices = "".join(option(row["name"], f'{row["name"]} · {row["model"]}', profile) for row in profiles)
    body = ('<section class="empty" id="analysis" aria-labelledby="result-title">'
            '<h2 id="result-title">Review a synthetic case</h2>'
            '<p>Choose a walkthrough case or select any case and model profile to run a replay.</p></section>')
    if result and case:
        analysis, meta = result["analysis"], result["meta"]
        status = analysis["status"]
        usable = status == "ok"
        state = "Analysis available" if usable else "No AI suggestion available"
        state_class = "available" if usable else "withheld"
        body = (
            f'<section class="result" id="analysis" aria-labelledby="result-title">'
            f'<header class="result-header"><div><p class="case-id">{escape(case)}</p>'
            f'<h2 id="result-title">{state}</h2></div><span class="status {state_class}">{escape(status)}</span></header>'
            f'<dl class="metrics"><div><dt>Model</dt><dd>{escape(meta["model"])}</dd></div>'
            f'<div><dt>Profile</dt><dd>{escape(meta["profile"])}</dd></div>'
            f'<div><dt>Provider</dt><dd>{escape(meta["provider"])}</dd></div>'
            f'<div><dt>Original run</dt><dd>{meta["duration_ms"] / 1000:.2f} s</dd></div>'
            f'<div><dt>Input tokens</dt><dd>{meta["tokens_in"]:,}</dd></div>'
            f'<div><dt>Output tokens</dt><dd>{meta["tokens_out"]:,}</dd></div></dl>'
            f'{case_context(fixtures[case])}'
        )
        if not usable:
            body += f'<div class="notice"><h3>Why the result was withheld</h3><p>{escape(analysis["reason"])}</p></div>'
        else:
            def evidence(paths: list[str]):
                entries = []
                for path in paths:
                    value = resolve(fixtures[case], path)
                    display = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
                    entries.append(
                        f'<details class="source"><summary><span>Source</span> <code>{escape(path)}</code></summary>'
                        f'<pre>{escape(display)}</pre></details>'
                    )
                return "".join(entries)

            for field, label in (("safety_flags", "Safety flags"),
                                 ("considerations", "Unconfirmed considerations")):
                if not analysis[field]:
                    continue
                body += f'<h3>{label}</h3><ul class="evidence">'
                for item in analysis[field]:
                    severity = item.get("severity")
                    marker = f'<strong class="severity {severity}">{severity.upper()}</strong>' if severity else ""
                    body += f'<li>{marker}<p>{escape(item["text"])}</p>{evidence(item["source"])}</li>'
                body += '</ul>'
            body += (f'<details class="model-summary"><summary>Recorded model summary</summary>'
                     f'<p>{escape(analysis["summary"])}</p></details>')
            if analysis["missing_information"]:
                body += '<h3>Missing information</h3><ul>'
                for item in analysis["missing_information"]:
                    body += f'<li><b>{escape(item["item"])}</b> · {escape(item["question_for_patient"])}</li>'
                body += '</ul>'
            if analysis["suggested_investigations"]:
                body += '<h3>For the clinician to consider</h3><ul>'
                body += "".join(f'<li>{escape(item)}</li>' for item in analysis["suggested_investigations"])
                body += '</ul>'
        raw = escape(json.dumps(result, indent=2, ensure_ascii=False))
        body += (f'<h3>Limitations</h3><p>{escape(analysis["limitations"])}</p>'
                 f'<details class="technical"><summary>Show raw JSON response</summary><pre>{raw}</pre></details></section>')
    walkthrough = walkthrough_links(case, profile)
    return page("Case review", "/", "analysis", f"""
<header class="intro"><h1>Case review</h1>
<p>Synthetic consultations for clinician review.</p></header>
<form method="get" action="/" aria-label="Run a case replay"><label>Case<select name="case">{cases}</select></label>
<label>Profile and model<select name="profile">{choices}</select></label>
<button type="submit">Run analysis</button></form>
<div class="workspace"><nav class="walkthrough" aria-label="Panel walkthrough"><h2>Panel walkthrough</h2>
<ol>{walkthrough}</ol></nav>{body}</div>""")
