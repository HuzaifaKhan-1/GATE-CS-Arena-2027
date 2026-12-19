export interface User {
  id: string;
  email: string;
  full_name: string;
  target_year: number;
  daily_study_goal_hours: number;
  created_at: string;
}

export interface AuthConfig {
  supabase_configured: boolean;
  allow_dev_auth: boolean;
  supabase_url?: string | null;
  database_persistent?: boolean;
  app_env?: string;
}

export interface SyllabusTopic {
  id: number;
  subject_id: number;
  name: string;
  slug: string;
  display_order: number;
  concept_revised: boolean;
  pyqs_completed: boolean;
  topic_test_completed: boolean;
  notes?: string | null;
  completion_percent: number;
}

export interface Subject {
  id: number;
  section_number: number;
  code: string;
  name: string;
  short_name: string;
  is_general_aptitude: boolean;
  default_mock_weight: number;
  description?: string | null;
  topics: SyllabusTopic[];
  completion_percent: number;
  total_topics: number;
  completed_steps: number;
  total_steps: number;
}

export interface SyllabusSummary {
  overall_completion_percent: number;
  total_topics: number;
  completed_steps: number;
  total_steps: number;
  subjects: Subject[];
}

export interface VideoLecture {
  id: number;
  subject_id: number;
  subject_name: string;
  subject_code: string;
  topic_id?: number | null;
  title: string;
  instructor?: string | null;
  youtube_url?: string | null;
  youtube_video_id?: string | null;
  duration_seconds: number;
  is_custom_url_slot: boolean;
  url_verified: boolean;
  unlock_test_slug: string;
  unlocked_test_id?: string | null;
  unlocked_test_unlocked: boolean;
  watched_seconds: number;
  last_position_seconds: number;
  watched_percentage: number;
  status: "not_started" | "in_progress" | "completed";
  completed_manually: boolean;
  last_watched_at?: string | null;
  completed_at?: string | null;
}

export interface VideoOverviewStats {
  overall_completion_percent: number;
  total_duration_seconds: number;
  total_watched_seconds: number;
  total_remaining_seconds: number;
  completed_lectures: number;
  pending_lectures: number;
  total_lectures: number;
  lectures: VideoLecture[];
}

export interface PYQOption {
  label: string;
  text: string;
}

export interface PYQQuestion {
  id: number;
  subject_id: number;
  subject_name: string;
  subject_code: string;
  topic_id?: number | null;
  topic_name?: string | null;
  exam_year: number;
  paper_set: string;
  question_number: string;
  question_type: "MCQ" | "MSQ" | "NAT";
  marks: number;
  negative_marks: number;
  difficulty: "easy" | "medium" | "hard";
  question_text: string;
  question_latex?: string | null;
  image_urls: string[];
  options: PYQOption[];
  correct_answer?: unknown;
  nat_range_min?: number | null;
  nat_range_max?: number | null;
  explanation?: string | null;
  explanation_type: string;
  source_reference_url?: string | null;
  answer_verified: boolean;
  needs_review: boolean;
  is_sample_preview: boolean;
  is_bookmarked: boolean;
  user_last_status?: string | null;
}

export interface TestSummary {
  id: string;
  slug?: string | null;
  title: string;
  description?: string | null;
  test_type: string;
  subject_id?: number | null;
  subject_name?: string | null;
  lecture_id?: number | null;
  duration_minutes: number;
  total_marks: number;
  total_questions: number;
  is_locked: boolean;
  lock_reason?: string | null;
  attempts_count: number;
  best_score?: number | null;
  best_accuracy?: number | null;
  last_attempt_id?: string | null;
}

export type PaletteStatus =
  | "not_visited"
  | "not_answered"
  | "answered"
  | "marked_for_review"
  | "answered_and_marked";

export interface AttemptQuestionItem {
  order: number;
  section_name: string;
  question: PYQQuestion;
  submitted_answer?: unknown;
  palette_status: PaletteStatus;
  is_marked_for_review: boolean;
  time_spent_seconds: number;
}

export interface TestAttemptSession {
  attempt_id: string;
  test_id: string;
  test_title: string;
  test_type: string;
  attempt_number: number;
  status: string;
  duration_minutes: number;
  started_at: string;
  time_consumed_seconds: number;
  questions: AttemptQuestionItem[];
}

export interface AttemptReviewItem {
  order: number;
  section_name: string;
  question: PYQQuestion;
  submitted_answer?: unknown;
  is_correct?: boolean | null;
  marks_awarded: number;
  time_spent_seconds: number;
}

export interface AttemptResult {
  attempt_id: string;
  test_id: string;
  test_title: string;
  test_type: string;
  attempt_number: number;
  status: string;
  started_at: string;
  submitted_at?: string | null;
  time_consumed_seconds: number;
  total_questions: number;
  attempted_count: number;
  correct_count: number;
  incorrect_count: number;
  unattempted_count: number;
  marks_obtained: number;
  max_marks: number;
  negative_marks: number;
  accuracy_percentage: number;
  subject_breakdown: Record<
    string,
    {
      subject_id: number;
      subject_name: string;
      total: number;
      attempted: number;
      correct: number;
      incorrect: number;
      marks_obtained: number;
      max_marks: number;
      accuracy: number;
    }
  >;
  topic_breakdown: Record<
    string,
    {
      topic_id: number | null;
      topic_name: string;
      subject_name: string;
      total: number;
      attempted: number;
      correct: number;
      incorrect: number;
      marks_obtained: number;
      max_marks: number;
      accuracy: number;
    }
  >;
  recommendation: {
    priority?: string;
    headline?: string;
    summary?: string;
    weak_topics?: string[];
    recommended_actions?: string[];
    avg_seconds_per_question?: number;
  };
  review_items: AttemptReviewItem[];
}

export interface MistakeEntry {
  id: string;
  question: PYQQuestion;
  last_wrong_answer?: unknown;
  failed_attempts: number;
  last_attempted_at: string;
  revision_status: "needs_revision" | "reviewing" | "mastered";
  personal_note?: string | null;
}

export interface RevisionScheduleItem {
  id: string;
  question_id: number;
  question_number: string;
  exam_year: number;
  subject_name: string;
  topic_name?: string | null;
  question_text: string;
  interval_days: number;
  scheduled_for: string;
  completed: boolean;
}

export interface AnalyticsDashboard {
  syllabus_completion_percent: number;
  video_completion_percent: number;
  pyqs_attempted: number;
  pyqs_solved_correctly: number;
  total_pyqs_in_bank: number;
  total_study_hours: number;
  subject_tests_completed: number;
  full_mocks_completed: number;
  current_average_accuracy: number;
  best_mock_score?: number | null;
  readiness_score: number;
  readiness_label: string;
  readiness_disclaimer: string;
  subject_analytics: Array<{
    subject_id: number;
    code?: string;
    subject_name: string;
    short_name: string;
    video_progress: number;
    pyq_total: number;
    pyq_attempted: number;
    pyq_solved: number;
    pyq_completion: number;
    pyq_correct: number;
    pyq_incorrect: number;
    accuracy: number;
    avg_time_seconds: number;
    weakest_topics: string[];
    strongest_topics: string[];
  }>;
  daily_study_chart: Array<{
    date: string;
    video_hours: number;
    practice_hours: number;
    mock_hours: number;
    total_hours: number;
  }>;
  weekly_progress_chart: Array<{
    week: string;
    study_hours: number;
    tests_completed: number;
  }>;
  mock_scores_chart: Array<{
    label: string;
    score: number;
    max_score: number;
    accuracy: number;
    date: string;
  }>;
  topic_strengths: Array<{
    topic_id: number;
    topic_name: string;
    subject_name: string;
    attempted: number;
    correct: number;
    incorrect: number;
    accuracy: number;
  }>;
  topic_weaknesses: Array<{
    topic_id: number;
    topic_name: string;
    subject_name: string;
    attempted: number;
    correct: number;
    incorrect: number;
    accuracy: number;
  }>;
}

export type NoteCategory = "formula" | "trick" | "remember" | "trap" | "comparison";

export interface LectureNote {
  id: string;
  lecture_id: number;
  topic_name: string;
  category: NoteCategory;
  title: string;
  content: string;
  highlight_formula?: string | null;
  image_url?: string | null;
  timestamp_seconds: number;
  end_timestamp_seconds?: number | null;
  source_type: string;
  is_starred: boolean;
  display_order: number;
  created_at: string;
  updated_at: string;
}

export interface LectureNotesCollection {
  lecture_id: number;
  lecture_title: string;
  subject_code: string;
  subject_name: string;
  total_notes: number;
  formula_count: number;
  trick_count: number;
  remember_count: number;
  trap_count: number;
  comparison_count: number;
  generation_mode: string;
  notes: LectureNote[];
}

export interface LectureFrameCaptureResult {
  created: boolean;
  reason: string;
  note?: LectureNote | null;
}
