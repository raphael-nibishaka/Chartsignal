# ChartSignal AI-use disclosure

OpenAI Codex in the Codex desktop app inspected the supplied package and used the user's pasted implementation plan. Codex drafted the architecture, implementation, tests, case-derived expectations, content annotations, reports and documentation. Shell and Python tool results supplied the executed test outcomes, recorded timings and token counters. ChatGPT is named in the initial workflow material. No separate ChatGPT session or model invocation was used or verified in this build.

- **Accepted.** FastAPI, canonical Pydantic models, SQLite, two replay providers, offline pytest, a simple HTML view and a fail-closed output pipeline.
- **Changed.** Used `sqlite3` instead of SQLAlchemy, bound tenant identity to the bearer credential and used exact fixture equality for replay. The original FHIR Bundle cannot inherit the native enalapril warning because it lacks the order.
- **Rejected.** Silent rewriting of recorded paths, treating an absent value as a normal finding, running a paid model for the exercise or claiming new live inference when using the supplied recording.

The initial expected-findings commit preceded access to the raw responses and the first replay. The official brief and plan already named some case themes. The expectations are independent of raw responses, with that limited prior exposure. Model output inspection and qualitative scoring were AI-assisted, using a frozen case-derived rubric. The scoring is provisional. Neither clinician ratings nor applicant manual verification have been claimed.

Codex ran the tests and replay, checked the original fixture hashes and exercised the local demo. The candidate should review every submitted line, verify the content annotations independently and practise explaining the source gate. No real patient records, model API calls or external submission were involved.

For Raphaell’s follow-up, Codex improved the reviewer layout, added three guided case links and checked the demo in a live browser. The follow-up changed how the prototype presents its results.

Codex then added the recorded encounter context and charts generated directly from the existing evaluation CSV. Tests checked chart counts against the baseline data, and browser checks covered the charts, case context and expanded evidence.
