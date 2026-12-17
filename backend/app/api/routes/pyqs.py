import random
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import (
    Bookmark,
    MistakeNotebook,
    PYQQuestion,
    Subject,
    SyllabusTopic,
    Test,
    TestAttempt,
    TestQuestion,
    User,
    UserResponse,
)
from app.schemas.schemas import (
    CustomTestCreate,
    PYQOption,
    PYQQuestionOut,
    SinglePYQCheckRequest,
    SinglePYQCheckResponse,
    TestSummaryOut,
)
from app.services.evaluation import evaluate_single_response

router = APIRouter(prefix="/pyqs", tags=["pyqs"])


def serialize_question(
    q: PYQQuestion,
    subjects_map: dict,
    topics_map: dict,
    bookmarked_ids: set,
    last_status_map: dict,
    include_answer: bool = True,
) -> PYQQuestionOut:
    subj = subjects_map.get(q.subject_id)
    topic = topics_map.get(q.topic_id) if q.topic_id else None
    opts = [
        PYQOption(label=str(o.get("label", "")), text=str(o.get("text", "")))
        for o in (q.options or [])
    ]
    return PYQQuestionOut(
        id=q.id,
        subject_id=q.subject_id,
        subject_name=subj.name if subj else "Unknown",
        subject_code=subj.code if subj else "UNK",
        topic_id=q.topic_id,
        topic_name=topic.name if topic else None,
        exam_year=q.exam_year,
        paper_set=q.paper_set,
        question_number=q.question_number,
        question_type=q.question_type,
        marks=float(q.marks),
        negative_marks=float(q.negative_marks),
        difficulty=q.difficulty,
        question_text=q.question_text,
        question_latex=q.question_latex,
        image_urls=q.image_urls or [],
        options=opts,
        correct_answer=q.correct_answer if include_answer else None,
        nat_range_min=q.nat_range_min if include_answer else None,
        nat_range_max=q.nat_range_max if include_answer else None,
        explanation=q.explanation if include_answer else None,
        explanation_type=q.explanation_type,
        source_reference_url=q.source_reference_url,
        answer_verified=q.answer_verified,
        needs_review=q.needs_review,
        is_sample_preview=q.is_sample_preview,
        is_bookmarked=q.id in bookmarked_ids,
        user_last_status=last_status_map.get(q.id),
    )


def get_user_question_status_map(db: Session, user_id: str) -> dict:
    rows = (
        db.query(UserResponse.question_id, UserResponse.is_correct)
        .join(TestAttempt, TestAttempt.id == UserResponse.attempt_id)
        .filter(TestAttempt.user_id == user_id, TestAttempt.status == "submitted")
        .order_by(TestAttempt.submitted_at.asc())
        .all()
    )
    status_map = {}
    for qid, is_corr in rows:
        if is_corr is True:
            status_map[qid] = "correct"
        elif is_corr is False:
            status_map[qid] = "incorrect"
    return status_map


@router.get("", response_model=List[PYQQuestionOut])
def list_pyqs(
    subject_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    exam_year: Optional[int] = None,
    question_type: Optional[str] = None,
    marks: Optional[float] = None,
    difficulty: Optional[str] = None,
    attempt_status: Optional[str] = Query(default=None, description="attempted|unattempted|correct|incorrect"),
    bookmarked_only: bool = False,
    include_flagged: bool = True,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PYQQuestion).filter(PYQQuestion.is_sample_preview.is_(False))
    if not include_flagged:
        query = query.filter(PYQQuestion.answer_verified.is_(True), PYQQuestion.needs_review.is_(False))
    if subject_id is not None:
        query = query.filter(PYQQuestion.subject_id == subject_id)
    if topic_id is not None:
        query = query.filter(PYQQuestion.topic_id == topic_id)
    if exam_year is not None:
        query = query.filter(PYQQuestion.exam_year == exam_year)
    if question_type is not None:
        query = query.filter(PYQQuestion.question_type == question_type.upper())
    if marks is not None:
        query = query.filter(PYQQuestion.marks == marks)
    if difficulty is not None:
        query = query.filter(PYQQuestion.difficulty == difficulty.lower())

    questions = query.order_by(PYQQuestion.exam_year.desc(), PYQQuestion.id.asc()).all()

    bookmarked_ids = {
        b.question_id
        for b in db.query(Bookmark).filter(Bookmark.user_id == current_user.id).all()
    }
    last_status_map = get_user_question_status_map(db, current_user.id)

    filtered = []
    for q in questions:
        if bookmarked_only and q.id not in bookmarked_ids:
            continue
        st = last_status_map.get(q.id)
        if attempt_status == "attempted" and st is None:
            continue
        if attempt_status == "unattempted" and st is not None:
            continue
        if attempt_status == "correct" and st != "correct":
            continue
        if attempt_status == "incorrect" and st != "incorrect":
            continue
        filtered.append(q)

    sliced = filtered[offset : offset + limit]
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}
    return [
        serialize_question(q, subjects_map, topics_map, bookmarked_ids, last_status_map)
        for q in sliced
    ]


@router.get("/years", response_model=List[int])
def list_available_years(db: Session = Depends(get_db)):
    rows = db.query(PYQQuestion.exam_year).distinct().order_by(PYQQuestion.exam_year.desc()).all()
    return [r[0] for r in rows]


@router.post("/{question_id}/check", response_model=SinglePYQCheckResponse)
def check_single_pyq(
    question_id: int,
    payload: SinglePYQCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(PYQQuestion).filter(PYQQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="PYQ question not found.")
    if not q.answer_verified or q.correct_answer is None:
        raise HTTPException(status_code=400, detail="Official answer for this question is pending verification.")

    is_correct, awarded, _ = evaluate_single_response(q, payload.answer)
    if is_correct is None:
        raise HTTPException(status_code=400, detail="Please submit a non-empty answer.")

    added_to_mistakes = False
    if not is_correct:
        now = datetime.now(timezone.utc)
        m = (
            db.query(MistakeNotebook)
            .filter(MistakeNotebook.user_id == current_user.id, MistakeNotebook.question_id == q.id)
            .first()
        )
        if m:
            m.failed_attempts += 1
            m.last_wrong_answer = payload.answer
            m.last_attempted_at = now
        else:
            db.add(
                MistakeNotebook(
                    user_id=current_user.id,
                    question_id=q.id,
                    last_wrong_answer=payload.answer,
                    failed_attempts=1,
                    last_attempted_at=now,
                    revision_status="needs_revision",
                )
            )
            added_to_mistakes = True
        db.commit()

    return SinglePYQCheckResponse(
        question_id=q.id,
        is_correct=is_correct,
        marks_awarded=awarded,
        correct_answer=q.correct_answer,
        explanation=q.explanation,
        explanation_type=q.explanation_type,
        added_to_mistakes=added_to_mistakes,
    )


@router.post("/{question_id}/bookmark")
def toggle_bookmark(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(PYQQuestion).filter(PYQQuestion.id == question_id).first()
    if not q:
        raise HTTPException(status_code=404, detail="PYQ question not found.")

    existing = (
        db.query(Bookmark)
        .filter(Bookmark.user_id == current_user.id, Bookmark.question_id == question_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"question_id": question_id, "is_bookmarked": False}

    db.add(Bookmark(user_id=current_user.id, question_id=question_id))
    db.commit()
    return {"question_id": question_id, "is_bookmarked": True}


@router.post("/custom-test", response_model=TestSummaryOut)
def create_custom_practice_test(
    payload: CustomTestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(PYQQuestion).filter(
        PYQQuestion.answer_verified.is_(True),
        PYQQuestion.is_sample_preview.is_(False),
    )
    if payload.subject_ids:
        query = query.filter(PYQQuestion.subject_id.in_(payload.subject_ids))
    if payload.topic_ids:
        query = query.filter(PYQQuestion.topic_id.in_(payload.topic_ids))
    if payload.exam_years:
        query = query.filter(PYQQuestion.exam_year.in_(payload.exam_years))
    if payload.question_types:
        query = query.filter(PYQQuestion.question_type.in_(payload.question_types))
    if payload.marks_filter:
        query = query.filter(PYQQuestion.marks.in_(payload.marks_filter))
    if payload.difficulty:
        query = query.filter(PYQQuestion.difficulty.in_(payload.difficulty))

    candidates = query.all()
    status_map = get_user_question_status_map(db, current_user.id)

    if payload.only_unattempted:
        candidates = [q for q in candidates if q.id not in status_map]

    if payload.only_weak_topics:
        weak_topic_ids = {
            q.topic_id
            for q in db.query(PYQQuestion)
            .join(MistakeNotebook, MistakeNotebook.question_id == PYQQuestion.id)
            .filter(
                MistakeNotebook.user_id == current_user.id,
                MistakeNotebook.revision_status != "mastered",
            )
            .all()
            if q.topic_id is not None
        }
        if weak_topic_ids:
            weak_candidates = [q for q in candidates if q.topic_id in weak_topic_ids]
            if weak_candidates:
                candidates = weak_candidates

    # Deduplicate by question ID and shuffle
    unique_qs = list({q.id: q for q in candidates}.values())
    if not unique_qs:
        raise HTTPException(status_code=400, detail="No verified PYQs matched your selected filters.")

    random.shuffle(unique_qs)
    selected = unique_qs[: payload.question_limit]
    total_marks = round(sum(float(q.marks) for q in selected), 2)

    test = Test(
        title=payload.title,
        description="Custom PYQ Practice Test generated from verified GATE previous-year questions.",
        test_type="custom_pyq",
        subject_id=payload.subject_ids[0] if len(payload.subject_ids) == 1 else None,
        duration_minutes=payload.duration_minutes,
        total_marks=total_marks,
        total_questions=len(selected),
        is_locked_by_lecture=False,
        config=payload.model_dump(),
        created_by=current_user.id,
    )
    db.add(test)
    db.flush()

    for idx, q in enumerate(selected, start=1):
        db.add(
            TestQuestion(
                test_id=test.id,
                question_id=q.id,
                section_name="Technical",
                question_order=idx,
            )
        )
    db.commit()
    db.refresh(test)

    return TestSummaryOut(
        id=test.id,
        slug=test.slug,
        title=test.title,
        description=test.description,
        test_type=test.test_type,
        subject_id=test.subject_id,
        duration_minutes=test.duration_minutes,
        total_marks=test.total_marks,
        total_questions=test.total_questions,
        is_locked=False,
    )
