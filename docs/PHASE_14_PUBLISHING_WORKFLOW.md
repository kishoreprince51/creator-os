# Publishing Workflow

1. Create a campaign with asset, version, checksum, storage reference, clearance
   and one or more destinations.
2. Validate metadata per platform.
3. Boss approves the campaign.
4. Submit creates one job per destination.
5. Each job asks Phase 13 for authorization.
6. Each job checks that the file exists and that its SHA-256 matches.
7. The adapter uploads.
8. The job records upload, processing and publication as separate states.
9. Verification reads only a stored platform publication ID.

States: CREATED, QUEUED, AUTHORIZING, PREPARING_MEDIA, UPLOADING, UPLOAD_COMPLETE,
PROCESSING, VERIFYING, PUBLISHED, FAILED, RETRY_WAIT, CANCELLED, DRAFT_UPLOADED,
AWAITING_USER_ACTION, BLOCKED, UNKNOWN_STATUS.

Campaign status is derived from its jobs: COMPLETED, PARTIAL, FAILED or PUBLISHING.
One platform failure does not roll back or change another job.
