import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.core.database import Base


def gen_uuid() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    supabase_uid = Column(String(36), unique=True, nullable=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    full_name = Column(String(255), nullable=False, default="GATE 2027 Aspirant")
    target_year = Column(Integer, nullable=False, default=2027)
    daily_study_goal_hours = Column(Float, nullable=False, default=6.0)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, autoincrement=True)
    section_number = Column(Integer, unique=True, nullable=False)
    code = Column(String(32), unique=True, nullable=False)
    name = Column(String(128), unique=True, nullable=False)
    short_name = Column(String(64), nullable=False)
    is_general_aptitude = Column(Boolean, nullable=False, default=False)
    default_mock_weight = Column(Integer, nullable=False, default=5)
    description = Column(Text, nullable=True)

    topics = relationship("SyllabusTopic", back_populates="subject", cascade="all, delete-orphan")
    lectures = relationship("VideoLecture", back_populates="subject", cascade="all, delete-orphan")


class SyllabusTopic(Base):
    __tablename__ = "syllabus_topics"
    __table_args__ = (UniqueConstraint("subject_id", "slug", name="uq_subject_topic_slug"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(255), nullable=False)
    display_order = Column(Integer, nullable=False, default=0)

    subject = relationship("Subject", back_populates="topics")


class UserTopicProgress(Base):
    __tablename__ = "user_topic_progress"
    __table_args__ = (UniqueConstraint("user_id", "topic_id", name="uq_user_topic"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("syllabus_topics.id", ondelete="CASCADE"), nullable=False, index=True)
    concept_revised = Column(Boolean, nullable=False, default=False)
    pyqs_completed = Column(Boolean, nullable=False, default=False)
    topic_test_completed = Column(Boolean, nullable=False, default=False)
    notes = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class VideoLecture(Base):
    __tablename__ = "video_lectures"

    id = Column(Integer, primary_key=True, autoincrement=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("syllabus_topics.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    instructor = Column(String(255), nullable=True)
    youtube_url = Column(Text, nullable=True)
    youtube_video_id = Column(String(32), nullable=True)
    duration_seconds = Column(Integer, nullable=False, default=0)
    is_custom_url_slot = Column(Boolean, nullable=False, default=False)
    url_verified = Column(Boolean, nullable=False, default=False)
    unlock_test_slug = Column(String(128), nullable=False)
    display_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    subject = relationship("Subject", back_populates="lectures")


class VideoProgress(Base):
    __tablename__ = "video_progress"
    __table_args__ = (UniqueConstraint("user_id", "lecture_id", name="uq_user_lecture"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lecture_id = Column(Integer, ForeignKey("video_lectures.id", ondelete="CASCADE"), nullable=False, index=True)
    watched_seconds = Column(Integer, nullable=False, default=0)
    last_position_seconds = Column(Integer, nullable=False, default=0)
    watched_percentage = Column(Float, nullable=False, default=0.0)
    status = Column(String(32), nullable=False, default="not_started")
    completed_manually = Column(Boolean, nullable=False, default=False)
    last_watched_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class PYQSource(Base):
    __tablename__ = "pyq_sources"
    __table_args__ = (UniqueConstraint("exam_year", "paper_set", name="uq_source_year_set"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    exam_year = Column(Integer, nullable=False, index=True)
    paper_set = Column(String(32), nullable=False, default="CS")
    organizing_institute = Column(String(128), nullable=False)
    question_paper_url = Column(Text, nullable=True)
    answer_key_url = Column(Text, nullable=True)
    verification_source = Column(Text, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class PYQQuestion(Base):
    __tablename__ = "pyq_questions"
    __table_args__ = (UniqueConstraint("exam_year", "paper_set", "question_number", name="uq_pyq_year_set_qnum"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(Integer, ForeignKey("pyq_sources.id", ondelete="SET NULL"), nullable=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="RESTRICT"), nullable=False, index=True)
    topic_id = Column(Integer, ForeignKey("syllabus_topics.id", ondelete="SET NULL"), nullable=True, index=True)
    exam_year = Column(Integer, nullable=False, index=True)
    paper_set = Column(String(32), nullable=False, default="CS")
    question_number = Column(String(32), nullable=False)
    question_type = Column(String(16), nullable=False)  # MCQ | MSQ | NAT
    marks = Column(Float, nullable=False)
    negative_marks = Column(Float, nullable=False, default=0.0)
    difficulty = Column(String(16), nullable=False, default="medium")
    question_text = Column(Text, nullable=False)
    question_latex = Column(Text, nullable=True)
    image_urls = Column(JSON, nullable=False, default=list)
    options = Column(JSON, nullable=False, default=list)  # [{label: "A", text: "..."}]
    correct_answer = Column(JSON, nullable=True)  # MCQ: "A", MSQ: ["A","C"], NAT: 42 or [41.5, 42.5]
    nat_range_min = Column(Float, nullable=True)
    nat_range_max = Column(Float, nullable=True)
    explanation = Column(Text, nullable=True)
    explanation_type = Column(String(32), nullable=False, default="ai_generated")
    source_reference_url = Column(Text, nullable=True)
    answer_verified = Column(Boolean, nullable=False, default=False)
    needs_review = Column(Boolean, nullable=False, default=True)
    is_sample_preview = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class OfficialAnswerKey(Base):
    __tablename__ = "official_answer_keys"
    __table_args__ = (UniqueConstraint("exam_year", "paper_set", "question_number", name="uq_key_year_set_qnum"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_id = Column(Integer, ForeignKey("pyq_sources.id", ondelete="CASCADE"), nullable=False)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=True)
    exam_year = Column(Integer, nullable=False)
    paper_set = Column(String(32), nullable=False, default="CS")
    question_number = Column(String(32), nullable=False)
    question_type = Column(String(16), nullable=False)
    official_key = Column(String(128), nullable=False)
    nat_min = Column(Float, nullable=True)
    nat_max = Column(Float, nullable=True)
    is_mta = Column(Boolean, nullable=False, default=False)  # Marks to All
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class Test(Base):
    __tablename__ = "tests"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    slug = Column(String(128), unique=True, nullable=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    test_type = Column(String(64), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    lecture_id = Column(Integer, ForeignKey("video_lectures.id", ondelete="SET NULL"), nullable=True)
    duration_minutes = Column(Integer, nullable=False, default=60)
    total_marks = Column(Float, nullable=False, default=0.0)
    total_questions = Column(Integer, nullable=False, default=0)
    is_locked_by_lecture = Column(Boolean, nullable=False, default=False)
    config = Column(JSON, nullable=False, default=dict)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class TestQuestion(Base):
    __tablename__ = "test_questions"
    __table_args__ = (UniqueConstraint("test_id", "question_id", name="uq_test_question"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=False)
    section_name = Column(String(64), nullable=False, default="Technical")
    question_order = Column(Integer, nullable=False)


class TestAttempt(Base):
    __tablename__ = "test_attempts"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    test_id = Column(String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_number = Column(Integer, nullable=False, default=1)
    status = Column(String(32), nullable=False, default="in_progress")
    started_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    time_consumed_seconds = Column(Integer, nullable=False, default=0)
    total_questions = Column(Integer, nullable=False, default=0)
    attempted_count = Column(Integer, nullable=False, default=0)
    correct_count = Column(Integer, nullable=False, default=0)
    incorrect_count = Column(Integer, nullable=False, default=0)
    unattempted_count = Column(Integer, nullable=False, default=0)
    marks_obtained = Column(Float, nullable=False, default=0.0)
    max_marks = Column(Float, nullable=False, default=0.0)
    negative_marks = Column(Float, nullable=False, default=0.0)
    accuracy_percentage = Column(Float, nullable=False, default=0.0)
    subject_breakdown = Column(JSON, nullable=False, default=dict)
    topic_breakdown = Column(JSON, nullable=False, default=dict)
    recommendation = Column(JSON, nullable=False, default=dict)


class UserResponse(Base):
    __tablename__ = "user_responses"
    __table_args__ = (UniqueConstraint("attempt_id", "question_id", name="uq_attempt_question"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    attempt_id = Column(String(36), ForeignKey("test_attempts.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=False)
    submitted_answer = Column(JSON, nullable=True)
    palette_status = Column(String(32), nullable=False, default="not_visited")
    is_marked_for_review = Column(Boolean, nullable=False, default=False)
    is_correct = Column(Boolean, nullable=True)
    marks_awarded = Column(Float, nullable=False, default=0.0)
    time_spent_seconds = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Bookmark(Base):
    __tablename__ = "bookmarks"
    __table_args__ = (UniqueConstraint("user_id", "question_id", name="uq_user_bookmark"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=False)
    note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class MistakeNotebook(Base):
    __tablename__ = "mistake_notebook"
    __table_args__ = (UniqueConstraint("user_id", "question_id", name="uq_user_mistake"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=False)
    last_wrong_answer = Column(JSON, nullable=True)
    failed_attempts = Column(Integer, nullable=False, default=1)
    last_attempted_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    revision_status = Column(String(32), nullable=False, default="needs_revision")
    personal_note = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class RevisionSchedule(Base):
    __tablename__ = "revision_schedule"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(Integer, ForeignKey("pyq_questions.id", ondelete="CASCADE"), nullable=False)
    source_attempt_id = Column(String(36), ForeignKey("test_attempts.id", ondelete="SET NULL"), nullable=True)
    interval_days = Column(Integer, nullable=False)
    scheduled_for = Column(DateTime(timezone=True), nullable=False)
    completed = Column(Boolean, nullable=False, default=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class MockTestHistory(Base):
    __tablename__ = "mock_test_history"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    attempt_id = Column(String(36), ForeignKey("test_attempts.id", ondelete="CASCADE"), unique=True, nullable=False)
    mock_mode = Column(String(64), nullable=False)
    exam_year = Column(Integer, nullable=True)
    score = Column(Float, nullable=False)
    max_score = Column(Float, nullable=False)
    accuracy_percentage = Column(Float, nullable=False)
    ga_score = Column(Float, nullable=False, default=0.0)
    tech_score = Column(Float, nullable=False, default=0.0)
    time_consumed_seconds = Column(Integer, nullable=False, default=0)
    completed_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class PYQImportBatch(Base):
    __tablename__ = "pyq_import_batches"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    uploaded_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    exam_year = Column(Integer, nullable=False)
    paper_set = Column(String(32), nullable=False, default="CS")
    question_pdf_filename = Column(String(255), nullable=True)
    answer_key_pdf_filename = Column(String(255), nullable=True)
    source_url = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="pending_review")
    total_extracted = Column(Integer, nullable=False, default=0)
    flagged_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class PYQStagedQuestion(Base):
    __tablename__ = "pyq_staged_questions"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    batch_id = Column(String(36), ForeignKey("pyq_import_batches.id", ondelete="CASCADE"), nullable=False, index=True)
    question_number = Column(String(32), nullable=False)
    question_type = Column(String(16), nullable=False, default="MCQ")
    marks = Column(Float, nullable=False, default=1.0)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True)
    topic_id = Column(Integer, ForeignKey("syllabus_topics.id", ondelete="SET NULL"), nullable=True)
    question_text = Column(Text, nullable=False)
    options = Column(JSON, nullable=False, default=list)
    extracted_answer = Column(JSON, nullable=True)
    image_paths = Column(JSON, nullable=False, default=list)
    extraction_confidence = Column(Float, nullable=False, default=0.5)
    validation_errors = Column(JSON, nullable=False, default=list)
    review_status = Column(String(32), nullable=False, default="pending")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class StudyLog(Base):
    __tablename__ = "study_logs"
    __table_args__ = (UniqueConstraint("user_id", "study_date", name="uq_user_study_date"),)

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    study_date = Column(Date, nullable=False, index=True)
    video_seconds = Column(Integer, nullable=False, default=0)
    practice_seconds = Column(Integer, nullable=False, default=0)
    mock_seconds = Column(Integer, nullable=False, default=0)


class LectureNote(Base):
    __tablename__ = "lecture_notes"

    id = Column(String(36), primary_key=True, default=gen_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    lecture_id = Column(Integer, ForeignKey("video_lectures.id", ondelete="CASCADE"), nullable=False, index=True)
    topic_name = Column(String(255), nullable=False, default="Core Concept")
    category = Column(String(32), nullable=False, default="remember")  # formula | trick | remember | trap | comparison
    title = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)
    highlight_formula = Column(Text, nullable=True)
    image_url = Column(Text, nullable=True)
    timestamp_seconds = Column(Integer, nullable=False, default=0)
    end_timestamp_seconds = Column(Integer, nullable=True)
    source_type = Column(String(32), nullable=False, default="auto_curated")  # auto_curated | auto_transcript | auto_ai | user_custom
    is_starred = Column(Boolean, nullable=False, default=False)
    display_order = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
