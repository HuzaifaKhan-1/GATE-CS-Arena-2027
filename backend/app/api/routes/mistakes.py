from datetime import datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.routes.pyqs import get_user_question_status_map, serialize_question
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import (
    Bookmark,
    MistakeNotebook,
    PYQQuestion,
    RevisionSchedule,
    Subject,
    SyllabusTopic,
    Test,
    TestQuestion,
    User,
)
from app.schemas.schemas import (
    MistakeEntryOut,
    MistakeUpdate,
    RevisionScheduleCreate,
    RevisionScheduleOut,
    TestSummaryOut,
)

router = APIRouter(prefix="/mistakes", tags=["mistakes"])


@router.get("", response_model=List[MistakeEntryOut])
def list_mistakes(
    subject_id: Optional[int] = None,
    topic_id: Optional[int] = None,
    revision_status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(MistakeNotebook)
        .filter(MistakeNotebook.user_id == current_user.id)
        .order_by(MistakeNotebook.last_attempted_at.desc())
        .all()
    )
    q_ids = [r.question_id for r in rows]
    questions_map = {q.id: q for q in db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()}
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}
    bookmarked_ids = {b.question_id for b in db.query(Bookmark).filter(Bookmark.user_id == current_user.id).all()}
    status_map = get_user_question_status_map(db, current_user.id)

    results = []
    for r in rows:
        q = questions_map.get(r.question_id)
        if not q:
            continue
        if subject_id is not None and q.subject_id != subject_id:
            continue
        if topic_id is not None and q.topic_id != topic_id:
            continue
        if revision_status and r.revision_status != revision_status:
            continue
        results.append(
            MistakeEntryOut(
                id=r.id,
                question=serialize_question(q, subjects_map, topics_map, bookmarked_ids, status_map),
                last_wrong_answer=r.last_wrong_answer,
                failed_attempts=r.failed_attempts,
                last_attempted_at=r.last_attempted_at,
                revision_status=r.revision_status,
                personal_note=r.personal_note,
            )
        )
    return results


@router.patch("/{mistake_id}")
def update_mistake(
    mistake_id: str,
    payload: MistakeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    m = (
        db.query(MistakeNotebook)
        .filter(MistakeNotebook.id == mistake_id, MistakeNotebook.user_id == current_user.id)
        .first()
    )
    if not m:
        raise HTTPException(status_code=404, detail="Mistake entry not found.")
    if payload.revision_status is not None:
        m.revision_status = payload.revision_status
    if payload.personal_note is not None:
        m.personal_note = payload.personal_note
    db.commit()
    return {"id": m.id, "revision_status": m.revision_status, "personal_note": m.personal_note}


@router.post("/reattempt-test", response_model=TestSummaryOut)
def create_mistake_reattempt_test(
    subject_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(MistakeNotebook)
        .filter(
            MistakeNotebook.user_id == current_user.id,
            MistakeNotebook.revision_status != "mastered",
        )
        .all()
    )
    q_ids = [r.question_id for r in rows]
    qs_query = db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids), PYQQuestion.answer_verified.is_(True))
    if subject_id is not None:
        qs_query = qs_query.filter(PYQQuestion.subject_id == subject_id)
    selected = qs_query.all()
    if not selected:
        raise HTTPException(status_code=400, detail="No unmastered mistakes match your filter.")

    total_marks = round(sum(float(q.marks) for q in selected), 2)
    test = Test(
        title="Mistake Notebook Reattempt Drill",
        description="Practice test compiled from your unmastered Mistake Notebook questions.",
        test_type="mistake_reattempt",
        subject_id=subject_id,
        duration_minutes=max(15, len(selected) * 3),
        total_marks=total_marks,
        total_questions=len(selected),
        is_locked_by_lecture=False,
        created_by=current_user.id,
    )
    db.add(test)
    db.flush()
    for idx, q in enumerate(selected, start=1):
        db.add(TestQuestion(test_id=test.id, question_id=q.id, section_name="Technical", question_order=idx))
    db.commit()
    db.refresh(test)

    return TestSummaryOut(
        id=test.id,
        title=test.title,
        description=test.description,
        test_type=test.test_type,
        subject_id=test.subject_id,
        duration_minutes=test.duration_minutes,
        total_marks=test.total_marks,
        total_questions=test.total_questions,
        is_locked=False,
    )


@router.post("/schedule")
def schedule_revisions(
    payload: RevisionScheduleCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    created_count = 0
    for qid in set(payload.question_ids):
        for days in payload.intervals:
            db.add(
                RevisionSchedule(
                    user_id=current_user.id,
                    question_id=qid,
                    source_attempt_id=payload.source_attempt_id,
                    interval_days=days,
                    scheduled_for=now + timedelta(days=days),
                )
            )
            created_count += 1
    db.commit()
    return {"scheduled_items": created_count}


@router.get("/schedule", response_model=List[RevisionScheduleOut])
def list_revisions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.user_id == current_user.id)
        .order_by(RevisionSchedule.completed.asc(), RevisionSchedule.scheduled_for.asc())
        .all()
    )
    q_ids = [r.question_id for r in rows]
    questions_map = {q.id: q for q in db.query(PYQQuestion).filter(PYQQuestion.id.in_(q_ids)).all()}
    subjects_map = {s.id: s for s in db.query(Subject).all()}
    topics_map = {t.id: t for t in db.query(SyllabusTopic).all()}

    out = []
    for r in rows:
        q = questions_map.get(r.question_id)
        if not q:
            continue
        subj = subjects_map.get(q.subject_id)
        topic = topics_map.get(q.topic_id) if q.topic_id else None
        out.append(
            RevisionScheduleOut(
                id=r.id,
                question_id=q.id,
                question_number=q.question_number,
                exam_year=q.exam_year,
                subject_name=subj.name if subj else "Unknown",
                topic_name=topic.name if topic else None,
                question_text=q.question_text[:220],
                interval_days=r.interval_days,
                scheduled_for=r.scheduled_for,
                completed=r.completed,
            )
        )
    return out


@router.patch("/schedule/{schedule_id}/complete")
def complete_revision_item(
    schedule_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = (
        db.query(RevisionSchedule)
        .filter(RevisionSchedule.id == schedule_id, RevisionSchedule.user_id == current_user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="Revision schedule entry not found.")
    item.completed = True
    item.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": item.id, "completed": True}
