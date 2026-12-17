from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.models import (
    MistakeNotebook,
    MockTestHistory,
    PYQQuestion,
    StudyLog,
    Subject,
    SyllabusTopic,
    Test,
    TestAttempt,
    TestQuestion,
    UserResponse,
)


def is_answer_empty(answer: Any) -> bool:
    if answer is None:
        return True
    if isinstance(answer, str) and answer.strip() == "":
        return True
    if isinstance(answer, list) and len(answer) == 0:
        return True
    return False


def evaluate_single_response(question: PYQQuestion, submitted_answer: Any) -> Tuple[Optional[bool], float, float]:
    """
    Evaluate a single GATE CS response using official GATE marking rules.

    Returns:
        (is_correct, marks_awarded, negative_marks_incurred)
        is_correct is None when unattempted.
    """
    if is_answer_empty(submitted_answer):
        return None, 0.0, 0.0

    # If the question's official answer is missing / unverified, do not silently grade as wrong/right.
    if not question.answer_verified or question.correct_answer is None:
        return None, 0.0, 0.0

    marks = float(question.marks)
    qtype = question.question_type.upper()

    if qtype == "MCQ":
        actual = str(submitted_answer).strip().upper()
        if isinstance(question.correct_answer, list):
            # Official key accepted multiple single-choice options (e.g. "A OR B")
            expected_opts = {str(x).strip().upper() for x in question.correct_answer}
            if actual in expected_opts:
                return True, round(marks, 4), 0.0
        else:
            expected = str(question.correct_answer).strip().upper()
            if actual == expected:
                return True, round(marks, 4), 0.0
        neg = round(marks / 3.0, 4)
        return False, -neg, neg

    if qtype == "MSQ":
        expected_set = {str(x).strip().upper() for x in (question.correct_answer or [])}
        if isinstance(submitted_answer, list):
            actual_set = {str(x).strip().upper() for x in submitted_answer}
        else:
            actual_set = {str(submitted_answer).strip().upper()}
        if actual_set == expected_set:
            return True, round(marks, 4), 0.0
        # MSQ: zero marks, no negative marking, no partial marks
        return False, 0.0, 0.0

    if qtype == "NAT":
        try:
            actual_val = float(str(submitted_answer).strip())
        except (ValueError, TypeError):
            return False, 0.0, 0.0

        # Handle multiple accepted NAT ranges e.g. [{"min": 2, "max": 2}, {"min": 4, "max": 4}]
        if isinstance(question.correct_answer, list) and question.correct_answer and isinstance(question.correct_answer[0], dict):
            for rng in question.correct_answer:
                if float(rng["min"]) <= actual_val <= float(rng["max"]):
                    return True, round(marks, 4), 0.0
            return False, 0.0, 0.0

        if question.nat_range_min is not None and question.nat_range_max is not None:
            if float(question.nat_range_min) <= actual_val <= float(question.nat_range_max):
                return True, round(marks, 4), 0.0
            return False, 0.0, 0.0

        if isinstance(question.correct_answer, list) and len(question.correct_answer) == 2:
            low, high = float(question.correct_answer[0]), float(question.correct_answer[1])
            if low <= actual_val <= high:
                return True, round(marks, 4), 0.0
            return False, 0.0, 0.0

        expected_val = float(question.correct_answer)
        # Tolerance fallback for exact floating NAT values when range isn't specified
        if abs(actual_val - expected_val) <= 0.01:
            return True, round(marks, 4), 0.0
        return False, 0.0, 0.0

    return None, 0.0, 0.0


def build_recommendation(
    test_title: str,
    accuracy: float,
    total_questions: int,
    attempted_count: int,
    time_consumed_seconds: int,
    duration_minutes: int,
    topic_breakdown: Dict[str, Dict[str, Any]],
    subject_breakdown: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Generate personalized, data-driven reattempt and revision recommendations
    from the user's actual test performance.
    """
    weak_topics = [
        t for t in topic_breakdown.values()
        if (t["incorrect"] > 0 and (t["accuracy"] < 60.0 or t["incorrect"] >= 2))
    ]
    weak_topics.sort(key=lambda x: (-x["incorrect"], x["accuracy"]))
    weak_topic_names = [t["topic_name"] for t in weak_topics[:3]]

    avg_seconds_per_q = (time_consumed_seconds / attempted_count) if attempted_count > 0 else 0
    time_ratio = time_consumed_seconds / max(duration_minutes * 60, 1)

    actions: List[str] = []
    priority = "steady"

    if attempted_count == 0:
        headline = "No questions attempted yet."
        summary = f"You submitted {test_title} without answering any questions. Review the underlying concepts and attempt the test fresh."
        actions = ["reattempt_same", "revise_concepts"]
        priority = "revise_and_reattempt"
    elif accuracy < 50.0:
        priority = "revise_and_reattempt"
        headline = "Concept revision and full reattempt recommended"
        if weak_topic_names:
            summary = (
                f"Your accuracy in {test_title} is {accuracy:.1f}%. "
                f"Focus on revising {', '.join(weak_topic_names)} first, then reattempt this test to build confidence."
            )
        else:
            summary = (
                f"Your accuracy in {test_title} is {accuracy:.1f}%, which is below 50%. "
                "Revise the lecture notes and core formulas before reattempting."
            )
        actions = ["revise_concepts", "reattempt_same", "schedule_revision"]
    elif 50.0 <= accuracy <= 70.0:
        priority = "fix_mistakes_and_practice"
        headline = "Good foundation — target your incorrect questions next"
        if weak_topic_names:
            summary = (
                f"Your performance in {test_title} is solid ({accuracy:.1f}% accuracy), "
                f"but {', '.join(weak_topic_names)} need improvement. Revise those topics and reattempt your incorrect questions before moving on."
            )
        else:
            summary = (
                f"You scored {accuracy:.1f}% accuracy in {test_title}. "
                "Review every incorrect answer in the Mistake Notebook and attempt a fresh PYQ set."
            )
        actions = ["attempt_incorrect", "fresh_pyq_set", "schedule_revision"]
    else:
        # Accuracy > 70%
        if time_ratio > 0.90 or avg_seconds_per_q > 175:
            priority = "timed_speed_practice"
            headline = "Strong accuracy, but work on solving speed"
            summary = (
                f"Excellent accuracy ({accuracy:.1f}%) in {test_title}, "
                f"though you averaged {int(avg_seconds_per_q)}s per attempted question. "
                "Do a timed practice drill to improve speed while scheduling missed questions for 2-day and 7-day revision."
            )
            actions = ["timed_practice", "schedule_revision", "move_forward"]
        else:
            priority = "move_forward"
            headline = "Ready to advance to the next subject"
            if weak_topic_names:
                summary = (
                    f"Strong performance ({accuracy:.1f}% accuracy) in {test_title}. "
                    f"Keep an eye on {', '.join(weak_topic_names)} by scheduling incorrect questions for 2-day and 7-day spaced revision, and proceed to the next lecture."
                )
            else:
                summary = (
                    f"Strong performance ({accuracy:.1f}% accuracy) in {test_title}. "
                    "Schedule any missed questions for spaced revision and move forward to your next subject."
                )
            actions = ["move_forward", "schedule_revision", "attempt_incorrect"]

    if any(t["incorrect"] >= 2 for t in topic_breakdown.values()):
        if "topic_targeted_practice" not in actions:
            actions.append("topic_targeted_practice")

    return {
        "priority": priority,
        "headline": headline,
        "summary": summary,
        "weak_topics": weak_topic_names,
        "recommended_actions": actions,
        "avg_seconds_per_question": round(avg_seconds_per_q, 1),
    }


def finalize_test_attempt(
    db: Session,
    attempt: TestAttempt,
    time_consumed_seconds: int,
) -> TestAttempt:
    test = db.query(Test).filter(Test.id == attempt.test_id).first()
    test_questions = (
        db.query(TestQuestion)
        .filter(TestQuestion.test_id == attempt.test_id)
        .order_by(TestQuestion.question_order)
        .all()
    )
    q_ids = [tq.question_id for tq in test_questions]
    questions_map = {
        q.id: q for q in db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()
    }
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}
    responses_map = {
        r.question_id: r
        for r in db.query(UserResponse).filter(UserResponse.attempt_id == attempt.id).all()
    }

    total_q = len(test_questions)
    attempted_count = 0
    correct_count = 0
    incorrect_count = 0
    unattempted_count = 0
    marks_obtained = 0.0
    max_marks = 0.0
    negative_marks = 0.0
    ga_score = 0.0
    tech_score = 0.0

    subject_breakdown: Dict[str, Dict[str, Any]] = {}
    topic_breakdown: Dict[str, Dict[str, Any]] = {}

    now = datetime.now(timezone.utc)

    for tq in test_questions:
        q = questions_map[tq.question_id]
        max_marks += float(q.marks)
        subj = subjects_map.get(q.subject_id)
        subj_name = subj.name if subj else "General"
        topic = topics_map.get(q.topic_id) if q.topic_id else None
        topic_name = topic.name if topic else "General"

        if subj_name not in subject_breakdown:
            subject_breakdown[subj_name] = {
                "subject_id": q.subject_id,
                "subject_name": subj_name,
                "total": 0,
                "attempted": 0,
                "correct": 0,
                "incorrect": 0,
                "marks_obtained": 0.0,
                "max_marks": 0.0,
                "accuracy": 0.0,
            }
        subject_breakdown[subj_name]["total"] += 1
        subject_breakdown[subj_name]["max_marks"] += float(q.marks)

        topic_key = f"{q.subject_id}:{topic_name}"
        if topic_key not in topic_breakdown:
            topic_breakdown[topic_key] = {
                "topic_id": q.topic_id,
                "topic_name": topic_name,
                "subject_name": subj_name,
                "total": 0,
                "attempted": 0,
                "correct": 0,
                "incorrect": 0,
                "marks_obtained": 0.0,
                "max_marks": 0.0,
                "accuracy": 0.0,
            }
        topic_breakdown[topic_key]["total"] += 1
        topic_breakdown[topic_key]["max_marks"] += float(q.marks)

        resp = responses_map.get(q.id)
        submitted_ans = resp.submitted_answer if resp else None
        is_correct, awarded, neg = evaluate_single_response(q, submitted_ans)

        if resp:
            resp.is_correct = is_correct
            resp.marks_awarded = awarded

        if is_correct is None:
            unattempted_count += 1
        else:
            attempted_count += 1
            subject_breakdown[subj_name]["attempted"] += 1
            topic_breakdown[topic_key]["attempted"] += 1

            if is_correct:
                correct_count += 1
                subject_breakdown[subj_name]["correct"] += 1
                topic_breakdown[topic_key]["correct"] += 1

                # If this question was previously in mistake notebook, increment status to reviewing
                existing_mistake = (
                    db.query(MistakeNotebook)
                    .filter(
                        MistakeNotebook.user_id == attempt.user_id,
                        MistakeNotebook.question_id == q.id,
                    )
                    .first()
                )
                if existing_mistake and existing_mistake.revision_status == "needs_revision":
                    existing_mistake.revision_status = "reviewing"
            else:
                incorrect_count += 1
                subject_breakdown[subj_name]["incorrect"] += 1
                topic_breakdown[topic_key]["incorrect"] += 1

                # Automatically add / update Mistake Notebook
                mistake = (
                    db.query(MistakeNotebook)
                    .filter(
                        MistakeNotebook.user_id == attempt.user_id,
                        MistakeNotebook.question_id == q.id,
                    )
                    .first()
                )
                if mistake:
                    mistake.failed_attempts += 1
                    mistake.last_wrong_answer = submitted_ans
                    mistake.last_attempted_at = now
                    if mistake.revision_status == "mastered":
                        mistake.revision_status = "needs_revision"
                else:
                    db.add(
                        MistakeNotebook(
                            user_id=attempt.user_id,
                            question_id=q.id,
                            last_wrong_answer=submitted_ans,
                            failed_attempts=1,
                            last_attempted_at=now,
                            revision_status="needs_revision",
                        )
                    )

        marks_obtained += awarded
        negative_marks += neg
        subject_breakdown[subj_name]["marks_obtained"] = round(
            subject_breakdown[subj_name]["marks_obtained"] + awarded, 2
        )
        topic_breakdown[topic_key]["marks_obtained"] = round(
            topic_breakdown[topic_key]["marks_obtained"] + awarded, 2
        )

        if subj and subj.is_general_aptitude:
            ga_score += awarded
        else:
            tech_score += awarded

    for s_val in subject_breakdown.values():
        s_val["accuracy"] = round(
            (s_val["correct"] / s_val["attempted"] * 100.0) if s_val["attempted"] > 0 else 0.0, 2
        )
    for t_val in topic_breakdown.values():
        t_val["accuracy"] = round(
            (t_val["correct"] / t_val["attempted"] * 100.0) if t_val["attempted"] > 0 else 0.0, 2
        )

    accuracy = round((correct_count / attempted_count * 100.0) if attempted_count > 0 else 0.0, 2)

    recommendation = build_recommendation(
        test_title=test.title if test else "Test",
        accuracy=accuracy,
        total_questions=total_q,
        attempted_count=attempted_count,
        time_consumed_seconds=time_consumed_seconds,
        duration_minutes=test.duration_minutes if test else 60,
        topic_breakdown=topic_breakdown,
        subject_breakdown=subject_breakdown,
    )

    attempt.status = "submitted"
    attempt.submitted_at = now
    attempt.time_consumed_seconds = time_consumed_seconds
    attempt.total_questions = total_q
    attempt.attempted_count = attempted_count
    attempt.correct_count = correct_count
    attempt.incorrect_count = incorrect_count
    attempt.unattempted_count = unattempted_count
    attempt.marks_obtained = round(marks_obtained, 2)
    attempt.max_marks = round(max_marks, 2)
    attempt.negative_marks = round(negative_marks, 2)
    attempt.accuracy_percentage = accuracy
    attempt.subject_breakdown = subject_breakdown
    attempt.topic_breakdown = topic_breakdown
    attempt.recommendation = recommendation

    # Log study time
    today = now.date()
    log = (
        db.query(StudyLog)
        .filter(StudyLog.user_id == attempt.user_id, StudyLog.study_date == today)
        .first()
    )
    is_mock = test and test.test_type.startswith("full_mock")
    if not log:
        log = StudyLog(user_id=attempt.user_id, study_date=today, video_seconds=0, practice_seconds=0, mock_seconds=0)
        db.add(log)
    if is_mock:
        log.mock_seconds = (log.mock_seconds or 0) + time_consumed_seconds
    else:
        log.practice_seconds = (log.practice_seconds or 0) + time_consumed_seconds

    if is_mock:
        existing_mock = db.query(MockTestHistory).filter(MockTestHistory.attempt_id == attempt.id).first()
        if not existing_mock:
            db.add(
                MockTestHistory(
                    user_id=attempt.user_id,
                    attempt_id=attempt.id,
                    mock_mode=test.test_type,
                    exam_year=(test.config or {}).get("exam_year"),
                    score=round(marks_obtained, 2),
                    max_score=round(max_marks, 2),
                    accuracy_percentage=accuracy,
                    ga_score=round(ga_score, 2),
                    tech_score=round(tech_score, 2),
                    time_consumed_seconds=time_consumed_seconds,
                    completed_at=now,
                )
            )

    db.commit()
    db.refresh(attempt)
    return attempt
