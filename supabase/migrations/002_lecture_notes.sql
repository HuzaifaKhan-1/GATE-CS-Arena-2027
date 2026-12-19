-- Automatic Dynamic Lecture Short Notes table
CREATE TABLE IF NOT EXISTS lecture_notes (
    id VARCHAR(36) PRIMARY KEY,
    user_id VARCHAR(36) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lecture_id INTEGER NOT NULL REFERENCES video_lectures(id) ON DELETE CASCADE,
    topic_name VARCHAR(255) NOT NULL DEFAULT 'Core Concept',
    category VARCHAR(32) NOT NULL DEFAULT 'remember',
    title VARCHAR(255) NOT NULL,
    content TEXT NOT NULL,
    highlight_formula TEXT,
    image_url TEXT,
    timestamp_seconds INTEGER NOT NULL DEFAULT 0,
    end_timestamp_seconds INTEGER,
    source_type VARCHAR(32) NOT NULL DEFAULT 'auto_curated',
    is_starred BOOLEAN NOT NULL DEFAULT FALSE,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_lecture_notes_user_lecture
    ON lecture_notes (user_id, lecture_id, timestamp_seconds);
