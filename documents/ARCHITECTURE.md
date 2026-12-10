# ChartSignal architecture

The API authenticates a tenant and selects an input adapter and server profile. The adapter builds a canonical encounter with stable evidence paths. The engine receives that encounter, invokes a configured provider, and checks strict JSON, schema, case ID, evidence paths and safety policy. It returns either a structured result or a reasoned abstention. SQLite stores request identity and outcomes. Native JSON and CDS Hooks card rendering live at the boundary. The reviewer view calls the same application pipeline with supplied fixtures.

Python 3.13, FastAPI and Pydantic handle transport and data validation. JSON Schema enforces the immutable handout schemas. SQLite uses the Python standard library to keep the transaction and deployment model small. Pytest and HTTPX exercise the service without network access.
