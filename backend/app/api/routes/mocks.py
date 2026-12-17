from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import MockTestHistory, PYQQuestion, Test, User
from app.schemas.schemas import MockGenerateRequest
from app.services.mock_generator import generate_full_length_mock

router = APIRouter(prefix="/mocks", tags=["mocks"])


@router.get("/overview")
def mocks_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Available official papers by year & set
    papers = (
        db.query(
            PYQQuestion.exam_year,
            PYQQuestion.paper_set,
            func.count(PYQQuestion.id).label("question_count"),
        )
        .filter(PYQQuestion.answer_verified.is_(True), PYQQuestion.is_sample_preview.is_(False))
        .group_by(PYQQuestion.exam_year, PYQQuestion.paper_set)
        .order_by(PYQQuestion.exam_year.desc(), PYQQuestion.paper_set.asc())
        .all()
    )

    available_papers = [
        {
            "exam_year": p.exam_year,
            "paper_set": p.paper_set,
            "question_count": p.question_count,
            "is_complete_65": p.question_count >= 65,
        }
        for p in papers
    ]

    history_rows = (
        db.query(MockTestHistory)
        .filter(MockTestHistory.user_id == current_user.id)
        .order_by(MockTestHistory.completed_at.desc())
        .all()
    )

    existing_mocks = (
        db.query(Test)
        .filter(Test.test_type.like("full_mock%"), (Test.created_by == current_user.id) | (Test.created_by.is_(None)))
        .order_by(Test.created_at.desc())
        .all()
    )

    return {
        "available_papers": available_papers,
        "mock_tests": [
            {
                "id": t.id,
                "title": t.title,
                "test_type": t.test_type,
                "total_questions": t.total_questions,
                "total_marks": t.total_marks,
                "duration_minutes": t.duration_minutes,
                "warning": (t.config or {}).get("warning"),
                "created_at": t.created_at,
            }
            for t in existing_mocks
        ],
        "history": [
            {
                "id": h.id,
                "attempt_id": h.attempt_id,
                "mock_mode": h.mock_mode,
                "exam_year": h.exam_year,
                "score": h.score,
                "max_score": h.max_score,
                "accuracy_percentage": h.accuracy_percentage,
                "ga_score": h.ga_score,
                "tech_score": h.tech_score,
                "time_consumed_seconds": h.time_consumed_seconds,
                "completed_at": h.completed_at,
            }
            for h in history_rows
        ],
    }


@router.post("/generate")
def generate_mock(
    payload: MockGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        test, warning = generate_full_length_mock(
            db=db,
            user_id=current_user.id,
            mode=payload.mode,
            exam_year=payload.exam_year,
            paper_set=payload.paper_set,
            subject_weights=payload.subject_weights,
            title=payload.title,
            prefer_unseen=payload.prefer_unseen,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "id": test.id,
        "title": test.title,
        "test_type": test.test_type,
        "total_questions": test.total_questions,
        "total_marks": test.total_marks,
        "duration_minutes": test.duration_minutes,
        "warning": warning,
    }
