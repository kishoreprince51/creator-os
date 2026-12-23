# Integration Test Report

Date: 2026-12-16

## 1. New tests

Command:
`cd backend && PYTHONPATH=. python -m pytest tests/test_media_discovery.py tests/test_integration_registry.py tests/test_observability.py tests/test_media_quality.py -q`

Result: 7 passed, 0 failed.

## 2. Application startup

Command:
`cd backend && PYTHONPATH=. python -c "from app.main import app; print(len(app.routes))"`

Result: 451 routes loaded.

## 3. Previous regression tests

- `tests/test_creator.py`, `tests/test_media.py`, `tests/test_workflow.py`: 13 passed.
- Playwright visual suite: 37 passed, 1 skipped.
- Browser crawl: 31 routes, 0 page errors.

## 4. Integration coverage

| Area | Test status |
|---|---|
| License-aware media discovery | Passed |
| Integration registry | Passed |
| Observability no-op mode | Passed |
| Media quality report | Passed |
| Workflow approval scoping | Passed |
| Creator LLM parsing | Passed |
| Whisper CPU fallback | Passed |

## 5. Remaining blocked items

- Real publishing adapters require credentials.
- Advanced media dependencies are optional.
- Langfuse and OpenTelemetry require configuration.
- External trend connectors require API access.
