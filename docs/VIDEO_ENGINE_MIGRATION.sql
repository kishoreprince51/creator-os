-- Creator OS video engine migration: durable video_jobs table.
-- The backend also creates this table automatically through SQLAlchemy metadata on startup
-- (create_all). This file is the explicit migration artifact for PostgreSQL deployments.
-- Apply with: psql "$DATABASE_URL" -f docs/VIDEO_ENGINE_MIGRATION.sql
-- Rollback: DROP TABLE IF EXISTS video_jobs;

CREATE TABLE IF NOT EXISTS video_jobs (
    id VARCHAR(36) PRIMARY KEY,
    workspace_id VARCHAR(36) NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id VARCHAR(120),
    project_id VARCHAR(120),
    workflow_type VARCHAR(40) NOT NULL,
    provider VARCHAR(80) NOT NULL,
    prompt TEXT,
    input_assets JSON DEFAULT '[]'::json,
    parameters JSON DEFAULT '{}'::json,
    status VARCHAR(20) NOT NULL DEFAULT 'QUEUED',
    progress INTEGER DEFAULT 0,
    stage VARCHAR(80) DEFAULT 'queued',
    error TEXT,
    error_code VARCHAR(80),
    scene_plan JSON DEFAULT '[]'::json,
    scene_outputs JSON DEFAULT '[]'::json,
    output_path VARCHAR(500),
    thumbnail_path VARCHAR(500),
    output_checksum VARCHAR(128),
    qa_report JSON DEFAULT '{}'::json,
    approval_id VARCHAR(64),
    approval_status VARCHAR(30),
    publish_approval_id VARCHAR(64),
    publish_approved BOOLEAN DEFAULT FALSE,
    cost_estimate DOUBLE PRECISION,
    cost_actual DOUBLE PRECISION,
    currency VARCHAR(10) DEFAULT 'USD',
    cost_approved BOOLEAN DEFAULT FALSE,
    cancel_requested BOOLEAN DEFAULT FALSE,
    attempt INTEGER DEFAULT 1,
    logs JSON DEFAULT '[]'::json,
    created_at TIMESTAMP DEFAULT NOW(),
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_video_jobs_workspace_id ON video_jobs (workspace_id);
CREATE INDEX IF NOT EXISTS ix_video_jobs_project_id ON video_jobs (project_id);
CREATE INDEX IF NOT EXISTS ix_video_jobs_workflow_type ON video_jobs (workflow_type);
CREATE INDEX IF NOT EXISTS ix_video_jobs_status ON video_jobs (status);
CREATE INDEX IF NOT EXISTS ix_video_jobs_created_at ON video_jobs (created_at);
