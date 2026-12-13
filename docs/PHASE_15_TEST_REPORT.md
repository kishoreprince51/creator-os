# Phase 15 Test Report

## Backend

Command:

`cd backend && rm -f test_creatoros.db && python -m pytest tests/test_analytics.py -q`

Result: 5 passed.

Covered:

- Metric capabilities and unavailable metrics.
- Manual import provenance and zero-valued metrics.
- Invalid metrics and negative values.
- Collection status `NOT_CONFIGURED`.
- Insights and recommendation sample size.
- Boss approval creates learning record.
- Forecast insufficient data and baseline prediction.
- Experiment validation and result.
- Report generation and workspace access.

## Frontend

Command:

`cd frontend && npm run build`

Result: build passed and `/analytics` route generated.

## Limitations

- Official platform adapters are not configured.
- Forecast evaluation against actual outcomes is not automated.
- Statistical significance testing is not implemented.
