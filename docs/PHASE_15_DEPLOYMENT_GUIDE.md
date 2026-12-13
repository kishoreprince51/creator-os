# Phase 15 Deployment Guide

1. Apply migration `6b4bb227215d_phase15_analytics_schema.py`.
2. Start the backend.
3. Build and serve the frontend.
4. Open `/analytics`.
5. Use `POST /api/v1/analytics/collect` to create collection jobs.
6. Configure platform credentials before official adapters can return data.
7. Use `POST /api/v1/analytics/import` for authorized manual values.
