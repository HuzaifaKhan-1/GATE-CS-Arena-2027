from datetime import date, timedelta
from typing import Any, Dict, List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.routes.syllabus import _build_syllabus_summary
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import (
    MockTestHistory,
    PYQQuestion,
    StudyLog,
    Subject,
    SyllabusTopic,
    Test,
    TestAttempt,
    User,
    UserResponse,
    VideoLecture,
    VideoProgress,
)
from app.schemas.schemas import AnalyticsDashboardOut

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("", response_model=AnalyticsDashboardOut)
def get_analytics_dashboard(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    syllabus = _build_syllabus_summary(db, current_user.id)

    # Video completion
    lectures = db.query(VideoLecture).all()
    v_progs = {
        p.lecture_id: p
        for p in db.query(VideoProgress).filter(VideoProgress.user_id == current_user.id).all()
    }
    total_vid_dur = sum(l.duration_seconds for l in lectures if l.duration_seconds > 0)
    total_vid_watched = sum(
        min(v_progs[l.id].watched_seconds, l.duration_seconds)
        for l in lectures
        if l.duration_seconds > 0 and l.id in v_progs
    )
    video_pct = round((total_vid_watched / total_vid_dur) * 100.0, 1) if total_vid_dur > 0 else 0.0

    # PYQs attempted & solved correctly (unique questions)
    submitted_attempts = (
        db.query(TestAttempt)
        .filter(TestAttempt.user_id == current_user.id, TestAttempt.status == "submitted")
        .order_by(TestAttempt.submitted_at.asc())
        .all()
    )
    attempt_ids = [a.id for a in submitted_attempts]
    tests_map = {t.id: t for t in db.query(Test).all()}

    responses = (
        db.query(UserResponse)
        .filter(UserResponse.attempt_id.in_(attempt_ids), UserResponse.is_correct.isnot(None))
        .all()
        if attempt_ids
        else []
    )
    total_pyqs_in_bank = db.query(PYQQuestion).filter(PYQQuestion.is_sample_preview.is_(False)).count()
    all_questions_map = {q.id: q for q in db.query(PYQQuestion).all()}
    subjects = db.query(Subject).order_by(Subject.section_number).all()
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}

    unique_attempted = set()
    unique_correct = set()
    subj_stats: Dict[int, Dict[str, Any]] = {
        s.id: {
            "subject_id": s.id,
            "code": s.code,
            "subject_name": s.name,
            "short_name": s.short_name,
            "video_progress": 0.0,
            "pyq_total": 0,
            "pyq_attempted": 0,
            "pyq_solved": 0,
            "pyq_correct": 0,
            "pyq_incorrect": 0,
            "accuracy": 0.0,
            "avg_time_seconds": 0.0,
            "time_sum": 0,
            "resp_count": 0,
        }
        for s in subjects
    }
    topic_stats: Dict[int, Dict[str, Any]] = {}

    for q in all_questions_map.values():
        if not q.is_sample_preview and q.subject_id in subj_stats:
            subj_stats[q.subject_id]["pyq_total"] += 1

    # Subject video progress
    for s in subjects:
        s_lecs = [l for l in lectures if l.subject_id == s.id and l.duration_seconds > 0]
        if s_lecs:
            s_dur = sum(l.duration_seconds for l in s_lecs)
            s_wat = sum(min(v_progs[l.id].watched_seconds, l.duration_seconds) for l in s_lecs if l.id in v_progs)
            subj_stats[s.id]["video_progress"] = round((s_wat / s_dur) * 100.0, 1) if s_dur > 0 else 0.0

    for r in responses:
        unique_attempted.add(r.question_id)
        if r.is_correct:
            unique_correct.add(r.question_id)
        q = all_questions_map.get(r.question_id)
        if not q:
            continue
        if q.subject_id in subj_stats:
            st = subj_stats[q.subject_id]
            st["resp_count"] += 1
            st["time_sum"] += r.time_spent_seconds or 0
            if r.is_correct:
                st["pyq_correct"] += 1
            else:
                st["pyq_incorrect"] += 1
        if q.topic_id and q.topic_id in topics_map:
            t = topics_map[q.topic_id]
            if t.id not in topic_stats:
                topic_stats[t.id] = {
                    "topic_id": t.id,
                    "topic_name": t.name,
                    "subject_name": subj_stats[q.subject_id]["short_name"] if q.subject_id in subj_stats else "",
                    "attempted": 0,
                    "correct": 0,
                    "incorrect": 0,
                    "accuracy": 0.0,
                }
            topic_stats[t.id]["attempted"] += 1
            if r.is_correct:
                topic_stats[t.id]["correct"] += 1
            else:
                topic_stats[t.id]["incorrect"] += 1

    for sid, st in subj_stats.items():
        # Count unique attempted & unique solved per subject
        s_qids = {qid for qid in unique_attempted if all_questions_map.get(qid) and all_questions_map[qid].subject_id == sid}
        s_solved_qids = {qid for qid in unique_correct if all_questions_map.get(qid) and all_questions_map[qid].subject_id == sid}
        st["pyq_attempted"] = len(s_qids)
        st["pyq_solved"] = len(s_solved_qids)
        st["pyq_completion"] = round((len(s_solved_qids) / st["pyq_total"]) * 100.0, 1) if st["pyq_total"] > 0 else 0.0
        st["accuracy"] = round((st["pyq_correct"] / st["resp_count"]) * 100.0, 1) if st["resp_count"] > 0 else 0.0
        st["avg_time_seconds"] = round(st["time_sum"] / st["resp_count"], 1) if st["resp_count"] > 0 else 0.0

    for ts in topic_stats.values():
        ts["accuracy"] = round((ts["correct"] / ts["attempted"]) * 100.0, 1) if ts["attempted"] > 0 else 0.0

    topic_list = list(topic_stats.values())
    topic_strengths = sorted(
        [t for t in topic_list if t["attempted"] >= 1 and t["accuracy"] >= 60.0],
        key=lambda x: (-x["accuracy"], -x["attempted"]),
    )[:8]
    topic_weaknesses = sorted(
        [t for t in topic_list if t["attempted"] >= 1 and (t["accuracy"] < 65.0 or t["incorrect"] >= 1)],
        key=lambda x: (x["accuracy"], -x["incorrect"]),
    )[:8]

    # Attach weakest/strongest topics per subject
    for sid, st in subj_stats.items():
        s_topics = [t for t in topic_list if topics_map[t["topic_id"]].subject_id == sid]
        st["weakest_topics"] = [t["topic_name"] for t in sorted(s_topics, key=lambda x: x["accuracy"])[:2] if t["accuracy"] < 70]
        st["strongest_topics"] = [t["topic_name"] for t in sorted(s_topics, key=lambda x: -x["accuracy"])[:2] if t["accuracy"] >= 70]

    # Study logs (last 14 days)
    today = date.today()
    start_day = today - timedelta(days=13)
    logs = (
        db.query(StudyLog)
        .filter(StudyLog.user_id == current_user.id, StudyLog.study_date >= start_day)
        .all()
    )
    logs_by_date = {l.study_date: l for l in logs}
    all_logs = db.query(StudyLog).filter(StudyLog.user_id == current_user.id).all()
    total_study_seconds = sum(l.video_seconds + l.practice_seconds + l.mock_seconds for l in all_logs)
    # Include video watched seconds if study logs haven't accumulated them yet
    total_study_hours = round(max(total_study_seconds, total_vid_watched) / 3600.0, 2)

    daily_chart = []
    for i in range(14):
        d = start_day + timedelta(days=i)
        l = logs_by_date.get(d)
        vid_m = round((l.video_seconds if l else 0) / 60.0, 1)
        prac_m = round((l.practice_seconds if l else 0) / 60.0, 1)
        mock_m = round((l.mock_seconds if l else 0) / 60.0, 1)
        daily_chart.append(
            {
                "date": d.strftime("%b %d"),
                "video_hours": round(vid_m / 60.0, 2),
                "practice_hours": round(prac_m / 60.0, 2),
                "mock_hours": round(mock_m / 60.0, 2),
                "total_hours": round((vid_m + prac_m + mock_m) / 60.0, 2),
            }
        )

    # Weekly progress (4 weeks)
    weekly_chart = []
    for w in range(3, -1, -1):
        w_end = today - timedelta(days=w * 7)
        w_start = w_end - timedelta(days=6)
        w_secs = sum(
            l.video_seconds + l.practice_seconds + l.mock_seconds
            for l in all_logs
            if w_start <= l.study_date <= w_end
        )
        w_tests = sum(
            1
            for a in submitted_attempts
            if a.submitted_at and w_start <= a.submitted_at.date() <= w_end
        )
        weekly_chart.append(
            {
                "week": f"{w_start.strftime('%b %d')}",
                "study_hours": round(w_secs / 3600.0, 2),
                "tests_completed": w_tests,
            }
        )

    # Tests & Mocks
    subject_tests_completed = sum(
        1 for a in submitted_attempts if tests_map.get(a.test_id) and not tests_map[a.test_id].test_type.startswith("full_mock")
    )
    mock_rows = (
        db.query(MockTestHistory)
        .filter(MockTestHistory.user_id == current_user.id)
        .order_by(MockTestHistory.completed_at.asc())
        .all()
    )
    full_mocks_completed = len(mock_rows)
    best_mock_score = max((m.score for m in mock_rows), default=None)

    avg_accuracy = round(
        (sum(a.accuracy_percentage for a in submitted_attempts) / len(submitted_attempts))
        if submitted_attempts
        else 0.0,
        1,
    )

    mock_scores_chart = [
        {
            "label": f"Mock {idx + 1}",
            "score": m.score,
            "max_score": m.max_score,
            "accuracy": m.accuracy_percentage,
            "date": m.completed_at.strftime("%b %d"),
        }
        for idx, m in enumerate(mock_rows)
    ]

    # Internal GATE Readiness Indicator (transparently labeled, never an AIR prediction)
    pyq_cov_pct = (len(unique_attempted) / total_pyqs_in_bank * 100.0) if total_pyqs_in_bank > 0 else 0.0
    mock_norm = (best_mock_score or 0.0)
    readiness_score = round(
        0.30 * syllabus.overall_completion_percent
        + 0.25 * video_pct
        + 0.25 * avg_accuracy
        + 0.10 * min(100.0, pyq_cov_pct * 2.0)
        + 0.10 * min(100.0, mock_norm),
        1,
    )
    if readiness_score >= 75:
        r_label = "Strong Momentum"
    elif readiness_score >= 45:
        r_label = "Building Consistency"
    elif readiness_score > 0:
        r_label = "Early Stage"
    else:
        r_label = "Not Started Yet"

    return AnalyticsDashboardOut(
        syllabus_completion_percent=syllabus.overall_completion_percent,
        video_completion_percent=video_pct,
        pyqs_attempted=len(unique_attempted),
        pyqs_solved_correctly=len(unique_correct),
        total_pyqs_in_bank=total_pyqs_in_bank,
        total_study_hours=total_study_hours,
        subject_tests_completed=subject_tests_completed,
        full_mocks_completed=full_mocks_completed,
        current_average_accuracy=avg_accuracy,
        best_mock_score=best_mock_score,
        readiness_score=readiness_score,
        readiness_label=r_label,
        readiness_disclaimer=(
            "Internal preparation progress index computed from your syllabus checklist, video hours, "
            "PYQ accuracy, and mock scores. This is NOT an official GATE rank or AIR prediction."
        ),
        subject_analytics=list(subj_stats.values()),
        daily_study_chart=daily_chart,
        weekly_progress_chart=weekly_chart,
        mock_scores_chart=mock_scores_chart,
        topic_strengths=topic_strengths,
        topic_weaknesses=topic_weaknesses,
    )
