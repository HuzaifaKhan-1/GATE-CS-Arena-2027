-- GATE CS ARENA 2027 - Initial PostgreSQL / Supabase Schema
-- Compatible with PostgreSQL 15+ and Supabase Auth

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Users
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    supabase_uid UUID UNIQUE,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT,
    full_name TEXT NOT NULL DEFAULT 'GATE 2027 Aspirant',
    target_year INTEGER NOT NULL DEFAULT 2027,
    daily_study_goal_hours NUMERIC(4,2) NOT NULL DEFAULT 6.0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Subjects (Official GATE CS 2027 Syllabus Sections + General Aptitude)
CREATE TABLE IF NOT EXISTS subjects (
    id SERIAL PRIMARY KEY,
    section_number INTEGER NOT NULL UNIQUE,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL UNIQUE,
    short_name TEXT NOT NULL,
    is_general_aptitude BOOLEAN NOT NULL DEFAULT FALSE,
    default_mock_weight INTEGER NOT NULL DEFAULT 5,
    description TEXT
);

-- 3. Syllabus Topics
CREATE TABLE IF NOT EXISTS syllabus_topics (
    id SERIAL PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE(subject_id, slug)
);

-- Per-user independent 3-status topic tracker
CREATE TABLE IF NOT EXISTS user_topic_progress (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    topic_id INTEGER NOT NULL REFERENCES syllabus_topics(id) ON DELETE CASCADE,
    concept_revised BOOLEAN NOT NULL DEFAULT FALSE,
    pyqs_completed BOOLEAN NOT NULL DEFAULT FALSE,
    topic_test_completed BOOLEAN NOT NULL DEFAULT FALSE,
    notes TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, topic_id)
);

-- 4. Video Lectures
CREATE TABLE IF NOT EXISTS video_lectures (
    id SERIAL PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES syllabus_topics(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    instructor TEXT,
    youtube_url TEXT,
    youtube_video_id TEXT,
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    is_custom_url_slot BOOLEAN NOT NULL DEFAULT FALSE,
    url_verified BOOLEAN NOT NULL DEFAULT FALSE,
    unlock_test_slug TEXT NOT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Video Progress
CREATE TABLE IF NOT EXISTS video_progress (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    lecture_id INTEGER NOT NULL REFERENCES video_lectures(id) ON DELETE CASCADE,
    watched_seconds INTEGER NOT NULL DEFAULT 0,
    last_position_seconds INTEGER NOT NULL DEFAULT 0,
    watched_percentage NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL DEFAULT 'not_started' CHECK (status IN ('not_started', 'in_progress', 'completed')),
    completed_manually BOOLEAN NOT NULL DEFAULT FALSE,
    last_watched_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, lecture_id)
);

-- 6. PYQ Sources
CREATE TABLE IF NOT EXISTS pyq_sources (
    id SERIAL PRIMARY KEY,
    exam_year INTEGER NOT NULL,
    paper_set TEXT NOT NULL DEFAULT 'CS',
    organizing_institute TEXT NOT NULL,
    question_paper_url TEXT,
    answer_key_url TEXT,
    verification_source TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(exam_year, paper_set)
);

-- 7. PYQ Questions
CREATE TABLE IF NOT EXISTS pyq_questions (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES pyq_sources(id) ON DELETE SET NULL,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE RESTRICT,
    topic_id INTEGER REFERENCES syllabus_topics(id) ON DELETE SET NULL,
    exam_year INTEGER NOT NULL,
    paper_set TEXT NOT NULL DEFAULT 'CS',
    question_number TEXT NOT NULL,
    question_type TEXT NOT NULL CHECK (question_type IN ('MCQ', 'MSQ', 'NAT')),
    marks NUMERIC(3,1) NOT NULL CHECK (marks IN (1.0, 2.0)),
    negative_marks NUMERIC(4,2) NOT NULL DEFAULT 0.0,
    difficulty TEXT NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy', 'medium', 'hard')),
    question_text TEXT NOT NULL,
    question_latex TEXT,
    image_urls JSONB NOT NULL DEFAULT '[]'::jsonb,
    options JSONB NOT NULL DEFAULT '[]'::jsonb,
    correct_answer JSONB,
    nat_range_min NUMERIC(12,4),
    nat_range_max NUMERIC(12,4),
    explanation TEXT,
    explanation_type TEXT NOT NULL DEFAULT 'ai_generated' CHECK (explanation_type IN ('official', 'community_verified', 'ai_generated')),
    source_reference_url TEXT,
    answer_verified BOOLEAN NOT NULL DEFAULT FALSE,
    needs_review BOOLEAN NOT NULL DEFAULT TRUE,
    is_sample_preview BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(exam_year, paper_set, question_number)
);

-- 8. Official Answer Keys
CREATE TABLE IF NOT EXISTS official_answer_keys (
    id SERIAL PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES pyq_sources(id) ON DELETE CASCADE,
    question_id INTEGER REFERENCES pyq_questions(id) ON DELETE CASCADE,
    exam_year INTEGER NOT NULL,
    paper_set TEXT NOT NULL DEFAULT 'CS',
    question_number TEXT NOT NULL,
    question_type TEXT NOT NULL,
    official_key TEXT NOT NULL,
    nat_min NUMERIC(12,4),
    nat_max NUMERIC(12,4),
    is_mta BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(exam_year, paper_set, question_number)
);

-- 9. Tests
CREATE TABLE IF NOT EXISTS tests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    slug TEXT UNIQUE,
    title TEXT NOT NULL,
    description TEXT,
    test_type TEXT NOT NULL CHECK (test_type IN ('lecture_pyq', 'subject_pyq', 'custom_pyq', 'full_mock_pyq_year', 'full_mock_mixed', 'full_mock_weighted', 'full_mock_weak', 'full_mock_timed', 'mistake_reattempt', 'bookmark_reattempt')),
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    lecture_id INTEGER REFERENCES video_lectures(id) ON DELETE SET NULL,
    duration_minutes INTEGER NOT NULL DEFAULT 60,
    total_marks NUMERIC(6,2) NOT NULL DEFAULT 0.0,
    total_questions INTEGER NOT NULL DEFAULT 0,
    is_locked_by_lecture BOOLEAN NOT NULL DEFAULT FALSE,
    config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Test Questions
CREATE TABLE IF NOT EXISTS test_questions (
    id SERIAL PRIMARY KEY,
    test_id UUID NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES pyq_questions(id) ON DELETE CASCADE,
    section_name TEXT NOT NULL DEFAULT 'Technical',
    question_order INTEGER NOT NULL,
    UNIQUE(test_id, question_id)
);

-- 11. Test Attempts
CREATE TABLE IF NOT EXISTS test_attempts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    test_id UUID NOT NULL REFERENCES tests(id) ON DELETE CASCADE,
    attempt_number INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'in_progress' CHECK (status IN ('in_progress', 'submitted', 'abandoned')),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    submitted_at TIMESTAMPTZ,
    time_consumed_seconds INTEGER NOT NULL DEFAULT 0,
    total_questions INTEGER NOT NULL DEFAULT 0,
    attempted_count INTEGER NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    incorrect_count INTEGER NOT NULL DEFAULT 0,
    unattempted_count INTEGER NOT NULL DEFAULT 0,
    marks_obtained NUMERIC(6,2) NOT NULL DEFAULT 0.0,
    max_marks NUMERIC(6,2) NOT NULL DEFAULT 0.0,
    negative_marks NUMERIC(6,2) NOT NULL DEFAULT 0.0,
    accuracy_percentage NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    subject_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    topic_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    recommendation JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- 12. User Responses
CREATE TABLE IF NOT EXISTS user_responses (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    attempt_id UUID NOT NULL REFERENCES test_attempts(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES pyq_questions(id) ON DELETE CASCADE,
    submitted_answer JSONB,
    palette_status TEXT NOT NULL DEFAULT 'not_visited' CHECK (palette_status IN ('not_visited', 'not_answered', 'answered', 'marked_for_review', 'answered_and_marked')),
    is_marked_for_review BOOLEAN NOT NULL DEFAULT FALSE,
    is_correct BOOLEAN,
    marks_awarded NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    time_spent_seconds INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(attempt_id, question_id)
);

-- 13. Bookmarks
CREATE TABLE IF NOT EXISTS bookmarks (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES pyq_questions(id) ON DELETE CASCADE,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, question_id)
);

-- 14. Mistake Notebook
CREATE TABLE IF NOT EXISTS mistake_notebook (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES pyq_questions(id) ON DELETE CASCADE,
    last_wrong_answer JSONB,
    failed_attempts INTEGER NOT NULL DEFAULT 1,
    last_attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revision_status TEXT NOT NULL DEFAULT 'needs_revision' CHECK (revision_status IN ('needs_revision', 'reviewing', 'mastered')),
    personal_note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(user_id, question_id)
);

-- 15. Revision Schedule
CREATE TABLE IF NOT EXISTS revision_schedule (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES pyq_questions(id) ON DELETE CASCADE,
    source_attempt_id UUID REFERENCES test_attempts(id) ON DELETE SET NULL,
    interval_days INTEGER NOT NULL CHECK (interval_days IN (2, 7, 14, 30)),
    scheduled_for TIMESTAMPTZ NOT NULL,
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 16. Mock Test History
CREATE TABLE IF NOT EXISTS mock_test_history (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    attempt_id UUID NOT NULL UNIQUE REFERENCES test_attempts(id) ON DELETE CASCADE,
    mock_mode TEXT NOT NULL,
    exam_year INTEGER,
    score NUMERIC(6,2) NOT NULL,
    max_score NUMERIC(6,2) NOT NULL,
    accuracy_percentage NUMERIC(5,2) NOT NULL,
    ga_score NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    tech_score NUMERIC(5,2) NOT NULL DEFAULT 0.0,
    time_consumed_seconds INTEGER NOT NULL DEFAULT 0,
    completed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 17. PYQ Import Staging (for PDF / Answer Key Validation Pipeline)
CREATE TABLE IF NOT EXISTS pyq_import_batches (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    uploaded_by UUID REFERENCES users(id) ON DELETE SET NULL,
    exam_year INTEGER NOT NULL,
    paper_set TEXT NOT NULL DEFAULT 'CS',
    question_pdf_filename TEXT,
    answer_key_pdf_filename TEXT,
    source_url TEXT,
    status TEXT NOT NULL DEFAULT 'pending_review' CHECK (status IN ('pending_review', 'partially_published', 'published', 'failed')),
    total_extracted INTEGER NOT NULL DEFAULT 0,
    flagged_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pyq_staged_questions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    batch_id UUID NOT NULL REFERENCES pyq_import_batches(id) ON DELETE CASCADE,
    question_number TEXT NOT NULL,
    question_type TEXT NOT NULL DEFAULT 'MCQ',
    marks NUMERIC(3,1) NOT NULL DEFAULT 1.0,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    topic_id INTEGER REFERENCES syllabus_topics(id) ON DELETE SET NULL,
    question_text TEXT NOT NULL,
    options JSONB NOT NULL DEFAULT '[]'::jsonb,
    extracted_answer JSONB,
    image_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
    extraction_confidence NUMERIC(4,2) NOT NULL DEFAULT 0.5,
    validation_errors JSONB NOT NULL DEFAULT '[]'::jsonb,
    review_status TEXT NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'approved', 'rejected', 'published')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 18. Study Logs (Daily Study Time Tracking)
CREATE TABLE IF NOT EXISTS study_logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    study_date DATE NOT NULL,
    video_seconds INTEGER NOT NULL DEFAULT 0,
    practice_seconds INTEGER NOT NULL DEFAULT 0,
    mock_seconds INTEGER NOT NULL DEFAULT 0,
    UNIQUE(user_id, study_date)
);
