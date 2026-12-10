# Recorded outputs: format and replay behaviour

`model_a.json` and `model_b.json` contain one recorded response per case (ten each), generated from **live model runs** on 9 December 2026:

| File | Model | Provider | Notes |
|---|---|---|---|
| `model_a.json` | **Qwen3 4B** | local Ollama | Open-weight, Q4_K_M, CPU-only, context 4096 |
| `model_b.json` | **DeepSeek Flash** | DeepSeek API | `deepseek-flash`, cloud API |

Both received the **same prompt** (`prompt_version: v1`), JSON output mode, temperature `0.2`, and the same ten cases. Model A used `num_predict: 700`; model B used `max_tokens: 4000`. Each case was run **once**. Outputs are stored verbatim; nothing was cleaned up or repaired.

These are genuine runs, not a benchmark. One run per case, one prompt, one temperature. Model A's latency is CPU inference on this machine; model B's latency includes network and API queueing. Do not read a single latency number as a production estimate.

## Top-level file

| Field | Meaning |
|---|---|
| `model` | `qwen3:4b` or `deepseek-flash` |
| `provider` | `ollama` or `deepseek` |
| `source` | `live-local` (Qwen) or `live-api` (DeepSeek) |
| `prompt_version` | `v1` |
| `generated_at` | timestamp |
| `notes` | run notes |
| `responses` | array of response objects |

## Response object

| Field | Meaning |
|---|---|
| `case_id` | `CASE-01` … `CASE-10` |
| `model` | model id |
| `provider` | provider id |
| `source` | `live-local` / `live-api` |
| `prompt_version` | prompt version |
| `status` | `ok`, `invalid`, `error`, or `timeout` |
| `latency_ms` | measured wall time, ms |
| `tokens_in`, `tokens_out` | measured prompt/completion tokens |
| `timestamp` | when the response was recorded |
| `http_status` | provider HTTP status (200 in this run) |
| `raw_text` | the unmodified model output (a JSON string) |
| `error` | error text when `status` is not `ok` |

## How your replay provider should behave

```python
def complete(case_id: str) -> ProviderResult:
    response = find_response(case_id)          # from model_a.json / model_b.json
    if response["status"] == "timeout":
        raise ProviderTimeout(response["error"])
    if response["status"] == "error":
        raise ProviderError(response["error"])
    return ProviderResult(
        raw_text=response["raw_text"],          # may be invalid JSON
        model=response["model"],
        latency_ms=response["latency_ms"],
        tokens_in=response["tokens_in"],
        tokens_out=response["tokens_out"],
    )
```

The replay provider should **not** clean up `raw_text`. Your service must parse it, validate it against `schemas/analysis_schema.json`, resolve every source, and convert a failure into a `no_suggestion` result.

## What is in this run

All 20 responses happened to be valid JSON and schema-valid, but several contain **wrong source paths**, and some miss important clinical findings or over-flag a normal case. Do not assume `status: "ok"` means safe or correct. Your job in Part B is to find and report them.

## Do not edit

Treat both files as read-only inputs. Copy them into your repository if your build expects them under a different path.
