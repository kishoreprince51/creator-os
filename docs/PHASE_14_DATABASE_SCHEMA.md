# Phase 14 Database Schema

Migration: `a3613f07254d_phase14_publishing_schema.py`.

Tables:
- platform_accounts
- encrypted_platform_credentials
- oauth_authorization_sessions
- publishing_campaigns
- publishing_campaign_destinations
- publishing_jobs
- publishing_job_events
- publishing_upload_sessions
- publishing_metadata_snapshots
- publishing_schedules
- publishing_platform_results
- publishing_verification_runs
- publishing_audit_events

Tokens live only in `encrypted_platform_credentials`. Jobs store checksum,
clearance ID, account ID, idempotency key and platform IDs.
