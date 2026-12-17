import random
from typing import Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.models.models import (
    MistakeNotebook,
    PYQQuestion,
    Subject,
    Test,
    TestAttempt,
    TestQuestion,
    UserResponse,
)


def _get_attempted_question_ids(db: Session, user_id: str) -> set:
    rows = (
        db.query(UserResponse.question_id)
        .join(TestAttempt, TestAttempt.id == UserResponse.attempt_id)
        .filter(
            TestAttempt.user_id == user_id,
            TestAttempt.status == "submitted",
            UserResponse.is_correct.isnot(None),
        )
        .distinct()
        .all()
    )
    return {r[0] for r in rows}


def _get_weak_topic_ids(db: Session, user_id: str) -> List[int]:
    mistakes = (
        db.query(PYQQuestion.topic_id)
        .join(MistakeNotebook, MistakeNotebook.question_id == PYQQuestion.id)
        .filter(
            MistakeNotebook.user_id == user_id,
            MistakeNotebook.revision_status != "mastered",
            PYQQuestion.topic_id.isnot(None),
        )
        .all()
    )
    return list({m[0] for m in mistakes if m[0] is not None})


def generate_full_length_mock(
    db: Session,
    user_id: str,
    mode: str,
    exam_year: Optional[int] = None,
    paper_set: str = "CS",
    subject_weights: Optional[Dict[int, int]] = None,
    title: Optional[str] = None,
    prefer_unseen: bool = True,
) -> Tuple[Test, Optional[str]]:
    """
    Generate a full-length GATE CS mock test (up to 65 questions / 100 marks / 180 mins,
    split into General Aptitude (10 Q, 15 marks) + Technical (55 Q, 85 marks))
    exclusively from verified official GATE PYQs without fabricating missing slots.
    Returns (test, warning_message).
    """
    subjects = db.query(Subject).order_by(Subject.section_number).all()
    ga_subject = next((s for s in subjects if s.is_general_aptitude), None)
    tech_subjects = [s for s in subjects if not s.is_general_aptitude]

    verified_qs = (
        db.query(PYQQuestion)
        .filter(PYQQuestion.answer_verified.is_(True), PYQQuestion.is_sample_preview.is_(False))
        .all()
    )

    attempted_ids = _get_attempted_question_ids(db, user_id)
    selected_ga: List[PYQQuestion] = []
    selected_tech: List[PYQQuestion] = []
    warning: Optional[str] = None

    if mode == "full_mock_pyq_year":
        if not exam_year:
            raise ValueError("exam_year is required for Previous-Year Full Paper mode.")
        paper_qs = [
            q for q in verified_qs
            if q.exam_year == exam_year and q.paper_set.upper() == paper_set.upper()
        ]
        if not paper_qs:
            raise ValueError(f"No verified PYQs found for GATE {exam_year} ({paper_set}).")

        # Sort in original question order
        def _q_sort(q: PYQQuestion):
            import re
            m = re.search(r"(\d+)", q.question_number)
            return int(m.group(1)) if m else 999

        paper_qs.sort(key=_q_sort)
        for q in paper_qs:
            if ga_subject and q.subject_id == ga_subject.id:
                selected_ga.append(q)
            else:
                selected_tech.append(q)

        total_found = len(selected_ga) + len(selected_tech)
        if total_found < 65:
            warning = (
                f"GATE {exam_year} ({paper_set}) currently has {total_found}/65 verified official questions in your bank. "
                "Missing slots were NOT filled with fabricated questions."
            )
        default_title = title or f"GATE {exam_year} ({paper_set}) Official PYQ Paper"

    else:
        # Pool selection for mixed / weighted / weak / timed mocks
        ga_pool = [q for q in verified_qs if ga_subject and q.subject_id == ga_subject.id]
        tech_pool = [q for q in verified_qs if not ga_subject or q.subject_id != ga_subject.id]

        def prioritize_unseen(pool: List[PYQQuestion]) -> List[PYQQuestion]:
            if not prefer_unseen and mode != "full_mock_timed":
                shuffled = list(pool)
                random.shuffle(shuffled)
                return shuffled
            unseen = [q for q in pool if q.id not in attempted_ids]
            seen = [q for q in pool if q.id in attempted_ids]
            random.shuffle(unseen)
            random.shuffle(seen)
            if mode == "full_mock_timed":
                return unseen  # strictly unseen questions when timed-unseen mode is requested
            return unseen + seen

        # Pick 10 GA (5 x 1-mark, 5 x 2-mark ideally)
        ga_ordered = prioritize_unseen(ga_pool)
        ga_1m = [q for q in ga_ordered if q.marks == 1.0][:5]
        ga_2m = [q for q in ga_ordered if q.marks == 2.0][:5]
        used_ids = {q.id for q in ga_1m + ga_2m}
        selected_ga = ga_1m + ga_2m
        if len(selected_ga) < 10:
            for q in ga_ordered:
                if q.id not in used_ids:
                    selected_ga.append(q)
                    used_ids.add(q.id)
                    if len(selected_ga) == 10:
                        break

        if mode == "full_mock_weak":
            weak_topics = set(_get_weak_topic_ids(db, user_id))
            weak_qs = [q for q in tech_pool if q.topic_id in weak_topics]
            other_qs = [q for q in tech_pool if q.topic_id not in weak_topics]
            ordered_tech = prioritize_unseen(weak_qs) + prioritize_unseen(other_qs)
            selected_tech = ordered_tech[:55]
            default_title = title or "Weak-Area Targeted GATE Mock (PYQ-Based)"

        elif mode == "full_mock_weighted" or mode == "full_mock_mixed":
            weights = subject_weights or {s.id: s.default_mock_weight for s in tech_subjects}
            total_w = max(sum(weights.values()), 1)
            by_subj: Dict[int, List[PYQQuestion]] = {}
            for s in tech_subjects:
                by_subj[s.id] = prioritize_unseen([q for q in tech_pool if q.subject_id == s.id])

            # Allocate proportional counts out of 55 technical questions
            for s in tech_subjects:
                target_n = round(55 * (weights.get(s.id, s.default_mock_weight) / total_w))
                chosen = by_subj[s.id][:target_n]
                for q in chosen:
                    if q.id not in used_ids and len(selected_tech) < 55:
                        selected_tech.append(q)
                        used_ids.add(q.id)

            # Top up to 55 from remaining unseen/seen technical pool without duplicates
            if len(selected_tech) < 55:
                for q in prioritize_unseen(tech_pool):
                    if q.id not in used_ids:
                        selected_tech.append(q)
                        used_ids.add(q.id)
                        if len(selected_tech) == 55:
                            break
            default_title = title or (
                "Subject-Weighted PYQ Mock" if mode == "full_mock_weighted" else "Balanced Multi-Year PYQ Mock"
            )

        else:
            # full_mock_timed (unseen questions)
            selected_tech = prioritize_unseen(tech_pool)[:55]
            default_title = title or "Timed Unseen-PYQ Practice Mock"

        total_found = len(selected_ga) + len(selected_tech)
        if total_found < 65:
            warning = (
                f"Generated {total_found}/65 questions from verified official PYQs currently in the bank "
                "(GA: {ga}, Technical: {tech}). Import additional GATE papers to reach full 65-question capacity."
            ).format(ga=len(selected_ga), tech=len(selected_tech))

    combined = [("General Aptitude", q) for q in selected_ga] + [("Technical", q) for q in selected_tech]
    if not combined:
        raise ValueError("No eligible verified PYQs available to build this mock test.")

    total_marks = round(sum(float(q.marks) for _, q in combined), 2)
    duration = 180 if len(combined) >= 55 else max(30, round(180 * (len(combined) / 65.0)))

    test = Test(
        title=default_title,
        description="PYQ-based GATE CS practice mock assembled exclusively from authentic previous-year questions.",
        test_type=mode,
        duration_minutes=duration,
        total_marks=total_marks,
        total_questions=len(combined),
        is_locked_by_lecture=False,
        config={
            "exam_year": exam_year,
            "paper_set": paper_set,
            "warning": warning,
            "is_pyq_based_mock": True,
        },
        created_by=user_id,
    )
    db.add(test)
    db.flush()

    for idx, (sec_name, q) in enumerate(combined, start=1):
        db.add(
            TestQuestion(
                test_id=test.id,
                question_id=q.id,
                section_name=sec_name,
                question_order=idx,
            )
        )

    db.commit()
    db.refresh(test)
    return test, warning
