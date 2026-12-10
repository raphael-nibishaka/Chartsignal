# ChartSignal — Part B2 open-weight reality check

**Simulated stand-in.** The supplied Qwen3 4B Ollama recording uses Q4_K_M, CPU-only, context 4096. The recording does not specify the CPU model, total RAM or peak memory. The authoring machine had about 7.7 GiB installed, about 0.74 GiB free when checked, and no Ollama or llama.cpp executable on PATH. No new inference ran.

| Case | Recorded wall seconds | Completion tokens | Service result |
|---|---:|---:|---|
| CASE-01 | 96.605 | 360 | ok |
| CASE-05 | 104.910 | 382 | unresolved_source |
| CASE-06 | 96.192 | 342 | unresolved_source |

**Valid output.** JSON and schema 3/3, all paths resolve 1/3, service release 1/3.

**Throughput proxy.** 3.64 output tokens per recorded wall-second, aggregated across the three rows. Wall time includes preprocessing and system overhead. Decode throughput and peak RAM/VRAM were unavailable.

**Cloud-equivalent scenario.** An assumed USD 0.05 per dedicated CPU instance-hour × 99.24 mean recorded seconds × 1,000 ÷ 3,600 = **USD 1.38/1,000** at full serial utilisation. This is an illustrative rate, with no idle capacity or hardware equivalence established.

- CASE-01 spots the class-related allergy concern. Its safety flag cites the allergy alone.
- CASE-05 misses the urgent ischemia concern. The API rejects nonexistent evidence paths.
- CASE-06 recognizes routine control, adds a low-value allergy flag and fails source validation.
