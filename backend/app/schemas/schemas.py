from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional, Union
from pydantic import BaseModel, EmailStr, Field, field_validator


# --- Auth & User ---
class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    full_name: str = Field(min_length=1, max_length=128)
    target_year: int = Field(default=2027, ge=2025, le=2035)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserSettingsUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    target_year: Optional[int] = Field(default=None, ge=2025, le=2035)
    daily_study_goal_hours: Optional[float] = Field(default=None, ge=0.5, le=18.0)


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    target_year: int
    daily_study_goal_hours: float
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Syllabus ---
class SyllabusTopicOut(BaseModel):
    id: int
    subject_id: int
    name: str
    slug: str
    display_order: int
    concept_revised: bool = False
    pyqs_completed: bool = False
    topic_test_completed: bool = False
    notes: Optional[str] = None
    completion_percent: float = 0.0


class SubjectOut(BaseModel):
    id: int
    section_number: int
    code: str
    name: str
    short_name: str
    is_general_aptitude: bool
    default_mock_weight: int
    description: Optional[str] = None
    topics: List[SyllabusTopicOut] = []
    completion_percent: float = 0.0
    total_topics: int = 0
    completed_steps: int = 0
    total_steps: int = 0


class TopicProgressUpdate(BaseModel):
    concept_revised: Optional[bool] = None
    pyqs_completed: Optional[bool] = None
    topic_test_completed: Optional[bool] = None
    notes: Optional[str] = None


class SyllabusSummaryOut(BaseModel):
    overall_completion_percent: float
    total_topics: int
    completed_steps: int
    total_steps: int
    subjects: List[SubjectOut]


# --- Video Lectures ---
class LectureOut(BaseModel):
    id: int
    subject_id: int
    subject_name: str
    subject_code: str
    topic_id: Optional[int] = None
    title: str
    instructor: Optional[str] = None
    youtube_url: Optional[str] = None
    youtube_video_id: Optional[str] = None
    duration_seconds: int
    is_custom_url_slot: bool
    url_verified: bool
    unlock_test_slug: str
    unlocked_test_id: Optional[str] = None
    unlocked_test_unlocked: bool = False
    watched_seconds: int = 0
    last_position_seconds: int = 0
    watched_percentage: float = 0.0
    status: Literal["not_started", "in_progress", "completed"] = "not_started"
    completed_manually: bool = False
    last_watched_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class LectureUrlUpdate(BaseModel):
    youtube_url: str = Field(min_length=5, max_length=512)
    instructor: Optional[str] = Field(default=None, max_length=128)
    duration_seconds: Optional[int] = Field(default=None, ge=0, le=86400)


class VideoProgressUpdate(BaseModel):
    watched_seconds: Optional[int] = Field(default=None, ge=0)
    last_position_seconds: Optional[int] = Field(default=None, ge=0)
    delta_seconds: Optional[int] = Field(default=None, ge=0, le=3600)
    mark_completed: Optional[bool] = None
    manual_percentage: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class VideoOverviewStats(BaseModel):
    overall_completion_percent: float
    total_duration_seconds: int
    total_watched_seconds: int
    total_remaining_seconds: int
    completed_lectures: int
    pending_lectures: int
    total_lectures: int
    lectures: List[LectureOut]


# --- PYQs ---
class PYQOption(BaseModel):
    label: str
    text: str


class PYQQuestionOut(BaseModel):
    id: int
    subject_id: int
    subject_name: str
    subject_code: str
    topic_id: Optional[int] = None
    topic_name: Optional[str] = None
    exam_year: int
    paper_set: str
    question_number: str
    question_type: Literal["MCQ", "MSQ", "NAT"]
    marks: float
    negative_marks: float
    difficulty: Literal["easy", "medium", "hard"]
    question_text: str
    question_latex: Optional[str] = None
    image_urls: List[str] = []
    options: List[PYQOption] = []
    correct_answer: Optional[Any] = None
    nat_range_min: Optional[float] = None
    nat_range_max: Optional[float] = None
    explanation: Optional[str] = None
    explanation_type: str
    source_reference_url: Optional[str] = None
    answer_verified: bool
    needs_review: bool
    is_sample_preview: bool
    is_bookmarked: bool = False
    user_last_status: Optional[str] = None  # correct | incorrect | unattempted


class SinglePYQCheckRequest(BaseModel):
    answer: Any


class SinglePYQCheckResponse(BaseModel):
    question_id: int
    is_correct: bool
    marks_awarded: float
    correct_answer: Any
    explanation: Optional[str] = None
    explanation_type: str
    added_to_mistakes: bool = False


class CustomTestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    subject_ids: List[int] = []
    topic_ids: List[int] = []
    exam_years: List[int] = []
    question_types: List[Literal["MCQ", "MSQ", "NAT"]] = []
    marks_filter: Optional[List[float]] = None
    difficulty: Optional[List[Literal["easy", "medium", "hard"]]] = None
    only_unattempted: bool = False
    only_weak_topics: bool = False
    question_limit: int = Field(default=20, ge=1, le=65)
    duration_minutes: int = Field(default=45, ge=5, le=180)


# --- Test Engine ---
class TestSummaryOut(BaseModel):
    id: str
    slug: Optional[str] = None
    title: str
    description: Optional[str] = None
    test_type: str
    subject_id: Optional[int] = None
    subject_name: Optional[str] = None
    lecture_id: Optional[int] = None
    duration_minutes: int
    total_marks: float
    total_questions: int
    is_locked: bool = False
    lock_reason: Optional[str] = None
    attempts_count: int = 0
    best_score: Optional[float] = None
    best_accuracy: Optional[float] = None
    last_attempt_id: Optional[str] = None


class AttemptQuestionItem(BaseModel):
    order: int
    section_name: str
    question: PYQQuestionOut
    submitted_answer: Optional[Any] = None
    palette_status: str = "not_visited"
    is_marked_for_review: bool = False
    time_spent_seconds: int = 0


class TestAttemptSessionOut(BaseModel):
    attempt_id: str
    test_id: str
    test_title: str
    test_type: str
    attempt_number: int
    status: str
    duration_minutes: int
    started_at: datetime
    time_consumed_seconds: int
    questions: List[AttemptQuestionItem]


class SaveResponseRequest(BaseModel):
    question_id: int
    submitted_answer: Optional[Any] = None
    palette_status: Literal[
        "not_visited", "not_answered", "answered", "marked_for_review", "answered_and_marked"
    ]
    is_marked_for_review: bool = False
    time_spent_delta_seconds: int = Field(default=0, ge=0, le=3600)


class SubmitAttemptRequest(BaseModel):
    time_consumed_seconds: int = Field(ge=0)


class AttemptReviewItem(BaseModel):
    order: int
    section_name: str
    question: PYQQuestionOut
    submitted_answer: Optional[Any] = None
    is_correct: Optional[bool] = None
    marks_awarded: float
    time_spent_seconds: int


class AttemptResultOut(BaseModel):
    attempt_id: str
    test_id: str
    test_title: str
    test_type: str
    attempt_number: int
    status: str
    started_at: datetime
    submitted_at: Optional[datetime] = None
    time_consumed_seconds: int
    total_questions: int
    attempted_count: int
    correct_count: int
    incorrect_count: int
    unattempted_count: int
    marks_obtained: float
    max_marks: float
    negative_marks: float
    accuracy_percentage: float
    subject_breakdown: Dict[str, Any]
    topic_breakdown: Dict[str, Any]
    recommendation: Dict[str, Any]
    review_items: List[AttemptReviewItem] = []


# --- Mock Generator ---
class MockGenerateRequest(BaseModel):
    mode: Literal[
        "full_mock_pyq_year",
        "full_mock_mixed",
        "full_mock_weighted",
        "full_mock_weak",
        "full_mock_timed",
    ]
    exam_year: Optional[int] = None
    paper_set: str = "CS"
    subject_weights: Optional[Dict[int, int]] = None
    title: Optional[str] = None
    prefer_unseen: bool = True


# --- Mistake Notebook & Revisions ---
class MistakeEntryOut(BaseModel):
    id: str
    question: PYQQuestionOut
    last_wrong_answer: Optional[Any] = None
    failed_attempts: int
    last_attempted_at: datetime
    revision_status: Literal["needs_revision", "reviewing", "mastered"]
    personal_note: Optional[str] = None


class MistakeUpdate(BaseModel):
    revision_status: Optional[Literal["needs_revision", "reviewing", "mastered"]] = None
    personal_note: Optional[str] = None


class RevisionScheduleCreate(BaseModel):
    question_ids: List[int]
    source_attempt_id: Optional[str] = None
    intervals: List[Literal[2, 7, 14, 30]] = [2, 7]


class RevisionScheduleOut(BaseModel):
    id: str
    question_id: int
    question_number: str
    exam_year: int
    subject_name: str
    topic_name: Optional[str] = None
    question_text: str
    interval_days: int
    scheduled_for: datetime
    completed: bool


# --- Analytics ---
class AnalyticsDashboardOut(BaseModel):
    syllabus_completion_percent: float
    video_completion_percent: float
    pyqs_attempted: int
    pyqs_solved_correctly: int
    total_pyqs_in_bank: int
    total_study_hours: float
    subject_tests_completed: int
    full_mocks_completed: int
    current_average_accuracy: float
    best_mock_score: Optional[float] = None
    readiness_score: float
    readiness_label: str
    readiness_disclaimer: str
    subject_analytics: List[Dict[str, Any]]
    daily_study_chart: List[Dict[str, Any]]
    weekly_progress_chart: List[Dict[str, Any]]
    mock_scores_chart: List[Dict[str, Any]]
    topic_strengths: List[Dict[str, Any]]
    topic_weaknesses: List[Dict[str, Any]]


# --- Importer ---
class StagedQuestionUpdate(BaseModel):
    question_number: Optional[str] = None
    question_type: Optional[Literal["MCQ", "MSQ", "NAT"]] = None
    marks: Optional[float] = None
    subject_id: Optional[int] = None
    topic_id: Optional[int] = None
    question_text: Optional[str] = None
    options: Optional[List[PYQOption]] = None
    extracted_answer: Optional[Any] = None
    review_status: Optional[Literal["pending", "approved", "rejected"]] = None


# --- Lecture Short Notes ---
NoteCategory = Literal["formula", "trick", "remember", "trap", "comparison"]


class LectureNoteOut(BaseModel):
    id: str
    lecture_id: int
    topic_name: str
    category: NoteCategory
    title: str
    content: str
    highlight_formula: Optional[str] = None
    image_url: Optional[str] = None
    timestamp_seconds: int
    end_timestamp_seconds: Optional[int] = None
    source_type: str
    is_starred: bool
    display_order: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LectureNoteCreate(BaseModel):
    topic_name: str = Field(default="Quick Capture", min_length=1, max_length=255)
    category: NoteCategory = "remember"
    title: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    highlight_formula: Optional[str] = None
    timestamp_seconds: int = Field(default=0, ge=0)
    is_starred: bool = False


class LectureNoteUpdate(BaseModel):
    topic_name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    category: Optional[NoteCategory] = None
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    content: Optional[str] = Field(default=None, min_length=1)
    highlight_formula: Optional[str] = None
    timestamp_seconds: Optional[int] = Field(default=None, ge=0)
    is_starred: Optional[bool] = None


class LectureNotesGenerateRequest(BaseModel):
    force_regenerate: bool = False
    current_position_seconds: Optional[int] = Field(default=None, ge=0)


class LectureNoteFromFrameRequest(BaseModel):
    timestamp_seconds: int = Field(default=0, ge=0)
    image_data_url: str = Field(min_length=32)
    ocr_text: Optional[str] = None
    vision_api_key: Optional[str] = None
    vision_provider: Literal["auto", "gemini", "openai"] = "auto"
    force_capture: bool = False


class LectureFrameCaptureOut(BaseModel):
    created: bool
    reason: str
    note: Optional[LectureNoteOut] = None


class LectureNotesCollectionOut(BaseModel):
    lecture_id: int
    lecture_title: str
    subject_code: str
    subject_name: str
    total_notes: int
    formula_count: int
    trick_count: int
    remember_count: int
    trap_count: int
    comparison_count: int
    generation_mode: str
    notes: List[LectureNoteOut]
