# Phase 15 API Documentation

Prefix: `/api/v1/analytics`

## Ingestion

- `POST /collect`
- `GET /collections`
- `GET /collections/{collection_id}`
- `POST /collections/{collection_id}/retry`
- `POST /import`
- `GET /sources`
- `GET /sources/capabilities`

## Overview and performance

- `GET /overview`
- `GET /platforms`
- `GET /platforms/{platform}`
- `GET /videos`
- `GET /videos/{publication_id}`
- `GET /videos/{publication_id}/history`
- `GET /comparisons`

## Intelligence

- `GET /insights`
- `POST /insights/analyze`
- `GET /recommendations`
- `POST /recommendations/{recommendation_id}/approve`
- `POST /recommendations/{recommendation_id}/reject`
- `GET /learning`
- `GET /learning/approved`

## Experiments

- `POST /experiments`
- `GET /experiments`
- `GET /experiments/{experiment_id}`
- `POST /experiments/{experiment_id}/start`
- `POST /experiments/{experiment_id}/observations`
- `POST /experiments/{experiment_id}/complete`
- `GET /experiments/{experiment_id}/results`

## Forecasting

- `POST /forecasts`
- `GET /forecasts`

## Reports and alerts

- `GET /reports`
- `POST /reports/generate`
- `GET /reports/{report_id}`
- `GET /alerts`
- `POST /alerts/detect`
- `POST /alerts/{alert_id}/acknowledge`
- `GET /audit`
