# Phase 12 Database Schema

Migration: `96d420d36167_phase12_moderation_schema.py`.

New tables:
- moderation_policy_versions
- moderation_categories
- moderation_rules
- moderation_runs
- moderation_findings
- moderation_asset_results
- moderation_decisions
- moderation_reviews
- moderation_appeals
- moderation_remediation_actions
- platform_policy_sources
- platform_policy_versions
- platform_policy_rules
- moderation_gate_events
- moderation_audit_events

All runtime tables carry workspace IDs where needed. Findings link to runs.
Runs link to assets and optional passport IDs. The Phase 11 passport and provenance
tables are not copied.
