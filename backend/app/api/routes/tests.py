import random
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.routes.pyqs import get_user_question_status_map, serialize_question
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import (
    Bookmark,
    PYQQuestion,
    Subject,
    SyllabusTopic,
    Test,
    TestAttempt,
    TestQuestion,
    User,
    UserResponse,
    VideoLecture,
    VideoProgress,
)
from app.schemas.schemas import (
    AttemptQuestionItem,
    AttemptResultOut,
    AttemptReviewItem,
    SaveResponseRequest,
    SubmitAttemptRequest,
    TestAttemptSessionOut,
    TestSummaryOut,
)
from app.services.evaluation import finalize_test_attempt

router = APIRouter(prefix="/tests", tags=["tests"])


def _is_test_locked(db: Session, user_id: str, test: Test) -> tuple[bool, Optional[str]]:
    if not test.is_locked_by_lecture or not test.lecture_id:
        return False, None
    prog = (
        db.query(VideoProgress)
        .filter(VideoProgress.user_id == user_id, VideoProgress.lecture_id == test.lecture_id)
        .first()
    )
    if prog and prog.status == "completed":
        return False, None
    lec = db.query(VideoLecture).filter(VideoLecture.id == test.lecture_id).first()
    lec_title = lec.title if lec else "the corresponding lecture"
    return True, f"Complete '{lec_title}' in Video Lectures to unlock this PYQ test."


def _serialize_test_summary(db: Session, user_id: str, test: Test, subjects_map: dict) -> TestSummaryOut:
    locked, reason = _is_test_locked(db, user_id, test)
    attempts = (
        db.query(TestAttempt)
        .filter(TestAttempt.user_id == user_id, TestAttempt.test_id == test.id, TestAttempt.status == "submitted")
        .order_by(TestAttempt.submitted_at.desc())
        .all()
    )
    best_score = max((a.marks_obtained for a in attempts), default=None)
    best_acc = max((a.accuracy_percentage for a in attempts), default=None)
    subj = subjects_map.get(test.subject_id) if test.subject_id else None

    return TestSummaryOut(
        id=test.id,
        slug=test.slug,
        title=test.title,
        description=test.description,
        test_type=test.test_type,
        subject_id=test.subject_id,
        subject_name=subj.name if subj else None,
        lecture_id=test.lecture_id,
        duration_minutes=test.duration_minutes,
        total_marks=float(test.total_marks),
        total_questions=test.total_questions,
        is_locked=locked,
        lock_reason=reason,
        attempts_count=len(attempts),
        best_score=best_score,
        best_accuracy=best_acc,
        last_attempt_id=attempts[0].id if attempts else None,
    )


@router.get("", response_model=List[TestSummaryOut])
def list_tests(
    test_type: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Test).filter((Test.created_by == current_user.id) | (Test.created_by.is_(None)))
    if test_type:
        query = query.filter(Test.test_type == test_type)
    else:
        query = query.filter(~Test.test_type.like("full_mock%"))

    tests = query.order_by(Test.is_locked_by_lecture.desc(), Test.created_at.desc()).all()
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    return [_serialize_test_summary(db, current_user.id, t, subjects_map) for t in tests]


@router.post("/{test_id}/start", response_model=TestAttemptSessionOut)
def start_or_resume_test(
    test_id: str,
    force_new: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    test = db.query(Test).filter(Test.id == test_id).first()
    if not test:
        raise HTTPException(status_code=404, detail="Test not found.")

    locked, reason = _is_test_locked(db, current_user.id, test)
    if locked:
        raise HTTPException(status_code=403, detail=reason or "Test is locked.")

    t_questions = (
        db.query(TestQuestion)
        .filter(TestQuestion.test_id == test.id)
        .order_by(TestQuestion.question_order)
        .all()
    )
    if not t_questions:
        raise HTTPException(status_code=400, detail="This test has no verified questions yet.")

    attempt = None
    if not force_new:
        attempt = (
            db.query(TestAttempt)
            .filter(
                TestAttempt.user_id == current_user.id,
                TestAttempt.test_id == test.id,
                TestAttempt.status == "in_progress",
            )
            .order_by(TestAttempt.started_at.desc())
            .first()
        )

    if not attempt:
        prev_count = (
            db.query(TestAttempt)
            .filter(TestAttempt.user_id == current_user.id, TestAttempt.test_id == test.id)
            .count()
        )
        attempt = TestAttempt(
            user_id=current_user.id,
            test_id=test.id,
            attempt_number=prev_count + 1,
            status="in_progress",
            total_questions=len(t_questions),
            max_marks=float(test.total_marks),
        )
        db.add(attempt)
        db.flush()

        for tq in t_questions:
            db.add(
                UserResponse(
                    attempt_id=attempt.id,
                    question_id=tq.question_id,
                    palette_status="not_visited",
                )
            )
        db.commit()
        db.refresh(attempt)

    return _build_attempt_session(db, current_user.id, test, attempt, t_questions)


def _build_attempt_session(
    db: Session,
    user_id: str,
    test: Test,
    attempt: TestAttempt,
    t_questions: List[TestQuestion],
) -> TestAttemptSessionOut:
    q_ids = [tq.question_id for tq in t_questions]
    questions_map = {q.id: q for q in db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()}
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}
    bookmarked_ids = {b.question_id for b in db.query(Bookmark).filter(Bookmark.user_id == user_id).all()}
    last_status_map = get_user_question_status_map(db, user_id)
    responses_map = {
        r.question_id: r
        for r in db.query(UserResponse).filter(UserResponse.attempt_id == attempt.id).all()
    }

    items = []
    for tq in t_questions:
        q = questions_map[tq.question_id]
        resp = responses_map.get(q.id)
        items.append(
            AttemptQuestionItem(
                order=tq.question_order,
                section_name=tq.section_name,
                question=serialize_question(
                    q, subjects_map, topics_map, bookmarked_ids, last_status_map, include_answer=False
                ),
                submitted_answer=resp.submitted_answer if resp else None,
                palette_status=resp.palette_status if resp else "not_visited",
                is_marked_for_review=bool(resp.is_marked_for_review) if resp else False,
                time_spent_seconds=resp.time_spent_seconds if resp else 0,
            )
        )

    return TestAttemptSessionOut(
        attempt_id=attempt.id,
        test_id=test.id,
        test_title=test.title,
        test_type=test.test_type,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        duration_minutes=test.duration_minutes,
        started_at=attempt.started_at,
        time_consumed_seconds=attempt.time_consumed_seconds,
        questions=items,
    )


@router.get("/attempts/{attempt_id}", response_model=TestAttemptSessionOut)
def get_attempt_session(
    attempt_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(TestAttempt)
        .filter(TestAttempt.id == attempt_id, TestAttempt.user_id == current_user.id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    test = db.query(Test).filter(Test.id == attempt.test_id).first()
    t_questions = (
        db.query(TestQuestion)
        .filter(TestQuestion.test_id == test.id)
        .order_by(TestQuestion.question_order)
        .all()
    )
    return _build_attempt_session(db, current_user.id, test, attempt, t_questions)


@router.patch("/attempts/{attempt_id}/response")
def save_attempt_response(
    attempt_id: str,
    payload: SaveResponseRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(TestAttempt)
        .filter(TestAttempt.id == attempt_id, TestAttempt.user_id == current_user.id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    if attempt.status != "in_progress":
        raise HTTPException(status_code=400, detail="Attempt has already been submitted.")

    resp = (
        db.query(UserResponse)
        .filter(UserResponse.attempt_id == attempt.id, UserResponse.question_id == payload.question_id)
        .first()
    )
    if not resp:
        resp = UserResponse(attempt_id=attempt.id, question_id=payload.question_id)
        db.add(resp)

    resp.submitted_answer = payload.submitted_answer
    resp.palette_status = payload.palette_status
    resp.is_marked_for_review = payload.is_marked_for_review
    resp.time_spent_seconds = (resp.time_spent_seconds or 0) + payload.time_spent_delta_seconds
    attempt.time_consumed_seconds = (attempt.time_consumed_seconds or 0) + payload.time_spent_delta_seconds

    db.commit()
    return {"status": "saved", "question_id": payload.question_id, "palette_status": resp.palette_status}


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResultOut)
def submit_test_attempt(
    attempt_id: str,
    payload: SubmitAttemptRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(TestAttempt)
        .filter(TestAttempt.id == attempt_id, TestAttempt.user_id == current_user.id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    if attempt.status == "submitted":
        return get_attempt_result(attempt_id, current_user, db)

    finalized = finalize_test_attempt(db, attempt, payload.time_consumed_seconds)
    return get_attempt_result(finalized.id, current_user, db)


@router.get("/attempts/{attempt_id}/result", response_model=AttemptResultOut)
def get_attempt_result(
    attempt_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(TestAttempt)
        .filter(TestAttempt.id == attempt_id, TestAttempt.user_id == current_user.id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")

    test = db.query(Test).filter(Test.id == attempt.test_id).first()
    t_questions = (
        db.query(TestQuestion)
        .filter(TestQuestion.test_id == test.id)
        .order_by(TestQuestion.question_order)
        .all()
    )
    q_ids = [tq.question_id for tq in t_questions]
    questions_map = {q.id: q for q in db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()}
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}
    bookmarked_ids = {b.question_id for b in db.query(Bookmark).filter(Bookmark.user_id == current_user.id).all()}
    last_status_map = get_user_question_status_map(db, current_user.id)
    responses_map = {
        r.question_id: r
        for r in db.query(UserResponse).filter(UserResponse.attempt_id == attempt.id).all()
    }

    review_items = []
    for tq in t_questions:
        q = questions_map[tq.question_id]
        resp = responses_map.get(q.id)
        review_items.append(
            AttemptReviewItem(
                order=tq.question_order,
                section_name=tq.section_name,
                question=serialize_question(
                    q, subjects_map, topics_map, bookmarked_ids, last_status_map, include_answer=True
                ),
                submitted_answer=resp.submitted_answer if resp else None,
                is_correct=resp.is_correct if resp else None,
                marks_awarded=float(resp.marks_awarded) if resp else 0.0,
                time_spent_seconds=resp.time_spent_seconds if resp else 0,
            )
        )

    return AttemptResultOut(
        attempt_id=attempt.id,
        test_id=test.id,
        test_title=test.title,
        test_type=test.test_type,
        attempt_number=attempt.attempt_number,
        status=attempt.status,
        started_at=attempt.started_at,
        submitted_at=attempt.submitted_at,
        time_consumed_seconds=attempt.time_consumed_seconds,
        total_questions=attempt.total_questions,
        attempted_count=attempt.attempted_count,
        correct_count=attempt.correct_count,
        incorrect_count=attempt.incorrect_count,
        unattempted_count=attempt.unattempted_count,
        marks_obtained=float(attempt.marks_obtained),
        max_marks=float(attempt.max_marks),
        negative_marks=float(attempt.negative_marks),
        accuracy_percentage=float(attempt.accuracy_percentage),
        subject_breakdown=attempt.subject_breakdown or {},
        topic_breakdown=attempt.topic_breakdown or {},
        recommendation=attempt.recommendation or {},
        review_items=review_items,
    )


@router.get("/{test_id}/history")
def get_test_history(
    test_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempts = (
        db.query(TestAttempt)
        .filter(TestAttempt.user_id == current_user.id, TestAttempt.test_id == test_id)
        .order_by(TestAttempt.attempt_number.desc())
        .all()
    )
    return [
        {
            "attempt_id": a.id,
            "attempt_number": a.attempt_number,
            "status": a.status,
            "marks_obtained": a.marks_obtained,
            "max_marks": a.max_marks,
            "accuracy_percentage": a.accuracy_percentage,
            "time_consumed_seconds": a.time_consumed_seconds,
            "submitted_at": a.submitted_at,
        }
        for a in attempts
    ]


@router.post("/attempts/{attempt_id}/derived", response_model=TestSummaryOut)
def create_derived_reattempt_test(
    attempt_id: str,
    mode: str = Query(pattern="^(incorrect|bookmarked|fresh)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    attempt = (
        db.query(TestAttempt)
        .filter(TestAttempt.id == attempt_id, TestAttempt.user_id == current_user.id)
        .first()
    )
    if not attempt:
        raise HTTPException(status_code=404, detail="Attempt not found.")
    orig_test = db.query(Test).filter(Test.id == attempt.test_id).first()

    if mode == "incorrect":
        q_ids = [
            r.question_id
            for r in db.query(UserResponse)
            .filter(UserResponse.attempt_id == attempt.id, UserResponse.is_correct.is_(False))
            .all()
        ]
        if not q_ids:
            raise HTTPException(status_code=400, detail="No incorrect questions in this attempt.")
        title = f"{orig_test.title} — Incorrect Questions Drill"
        ttype = "mistake_reattempt"
    elif mode == "bookmarked":
        orig_q_ids = [
            tq.question_id for tq in db.query(TestQuestion).filter(TestQuestion.test_id == orig_test.id).all()
        ]
        q_ids = [
            b.question_id
            for b in db.query(Bookmark)
            .filter(Bookmark.user_id == current_user.id, Bookmark.question_id.in_(orig_q_ids))
            .all()
        ]
        if not q_ids:
            raise HTTPException(status_code=400, detail="No bookmarked questions from this test.")
        title = f"{orig_test.title} — Bookmarked Review"
        ttype = "bookmark_reattempt"
    else:
        # Fresh unseen PYQs from same subject
        seen_ids = set(get_user_question_status_map(db, current_user.id).keys())
        query = db.query(PYQQuestion).filter(
            PYQQuestion.answer_verified.is_(True),
            PYQQuestion.is_sample_preview.is_(False),
        )
        if orig_test.subject_id:
            query = query.filter(PYQQuestion.subject_id == orig_test.subject_id)
        candidates = [q for q in query.all() if q.id not in seen_ids]
        if not candidates:
            raise HTTPException(status_code=400, detail="All verified PYQs for this subject have been attempted.")
        random.shuffle(candidates)
        q_ids = [q.id for q in candidates[:20]]
        title = f"{orig_test.title} — Fresh Unseen PYQ Set"
        ttype = "custom_pyq"

    selected_qs = db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()
    total_marks = round(sum(float(q.marks) for q in selected_qs), 2)
    new_test = Test(
        title=title,
        description=f"Targeted reattempt derived from attempt #{attempt.attempt_number}.",
        test_type=ttype,
        subject_id=orig_test.subject_id,
        duration_minutes=max(15, len(selected_qs) * 3),
        total_marks=total_marks,
        total_questions=len(selected_qs),
        is_locked_by_lecture=False,
        created_by=current_user.id,
    )
    db.add(new_test)
    db.flush()
    for idx, q in enumerate(selected_qs, start=1):
        db.add(TestQuestion(test_id=new_test.id, question_id=q.id, section_name="Technical", question_order=idx))
    db.commit()
    db.refresh(new_test)
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    return _serialize_test_summary(db, current_user.id, new_test, subjects_map)
