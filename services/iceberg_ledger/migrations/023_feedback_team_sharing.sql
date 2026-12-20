ALTER TABLE workspace_feedback ADD COLUMN share_with_admins boolean NOT NULL DEFAULT false;
ALTER TABLE workspace_feedback ADD COLUMN updated_at timestamptz NOT NULL DEFAULT now();
CREATE INDEX workspace_feedback_shared_recent ON workspace_feedback(workspace_id,updated_at DESC,id DESC)
    WHERE share_with_admins;
