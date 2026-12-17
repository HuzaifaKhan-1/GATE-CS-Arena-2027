from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import Subject, SyllabusTopic, User, UserTopicProgress
from app.schemas.schemas import (
    SubjectOut,
    SyllabusSummaryOut,
    SyllabusTopicOut,
    TopicProgressUpdate,
)

router = APIRouter(prefix="/syllabus", tags=["syllabus"])


def _build_syllabus_summary(db: Session, user_id: str) -> SyllabusSummaryOut:
    subjects = db.query(Subject).order_by(Subject.section_number).all()
    topics = db.query(SyllabusTopic).order_by(SyllabusTopic.display_order).all()
    progress_rows = db.query(UserTopicProgress).filter(UserTopicProgress.user_id == user_id).all()
    prog_map = {p.topic_id: p for p in progress_rows}

    topics_by_subject = {}
    for t in topics:
        topics_by_subject.setdefault(t.subject_id, []).append(t)

    subject_outs = []
    grand_total_steps = 0
    grand_completed_steps = 0
    grand_total_topics = 0

    for subj in subjects:
        subj_topics = topics_by_subject.get(subj.id, [])
        topic_outs = []
        subj_steps = len(subj_topics) * 3
        subj_completed = 0

        for t in subj_topics:
            p = prog_map.get(t.id)
            c_rev = bool(p.concept_revised) if p else False
            p_comp = bool(p.pyqs_completed) if p else False
            t_comp = bool(p.topic_test_completed) if p else False
            steps_done = int(c_rev) + int(p_comp) + int(t_comp)
            subj_completed += steps_done
            topic_outs.append(
                SyllabusTopicOut(
                    id=t.id,
                    subject_id=t.subject_id,
                    name=t.name,
                    slug=t.slug,
                    display_order=t.display_order,
                    concept_revised=c_rev,
                    pyqs_completed=p_comp,
                    topic_test_completed=t_comp,
                    notes=p.notes if p else None,
                    completion_percent=round((steps_done / 3.0) * 100.0, 1),
                )
            )

        grand_total_topics += len(subj_topics)
        grand_total_steps += subj_steps
        grand_completed_steps += subj_completed
        subj_pct = round((subj_completed / subj_steps) * 100.0, 1) if subj_steps > 0 else 0.0

        subject_outs.append(
            SubjectOut(
                id=subj.id,
                section_number=subj.section_number,
                code=subj.code,
                name=subj.name,
                short_name=subj.short_name,
                is_general_aptitude=subj.is_general_aptitude,
                default_mock_weight=subj.default_mock_weight,
                description=subj.description,
                topics=topic_outs,
                completion_percent=subj_pct,
                total_topics=len(subj_topics),
                completed_steps=subj_completed,
                total_steps=subj_steps,
            )
        )

    overall_pct = round((grand_completed_steps / grand_total_steps) * 100.0, 1) if grand_total_steps > 0 else 0.0
    return SyllabusSummaryOut(
        overall_completion_percent=overall_pct,
        total_topics=grand_total_topics,
        completed_steps=grand_completed_steps,
        total_steps=grand_total_steps,
        subjects=subject_outs,
    )


@router.get("", response_model=SyllabusSummaryOut)
def get_syllabus(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _build_syllabus_summary(db, current_user.id)


@router.patch("/topics/{topic_id}", response_model=SyllabusTopicOut)
def update_topic_progress(
    topic_id: int,
    payload: TopicProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    topic = db.query(SyllabusTopic).filter(SyllabusTopic.id == topic_id).first()
    if not topic:
        raise HTTPException(status_code=404, detail="Syllabus topic not found.")

    prog = (
        db.query(UserTopicProgress)
        .filter(
            UserTopicProgress.user_id == current_user.id,
            UserTopicProgress.topic_id == topic_id,
        )
        .first()
    )
    if not prog:
        prog = UserTopicProgress(user_id=current_user.id, topic_id=topic_id)
        db.add(prog)

    if payload.concept_revised is not None:
        prog.concept_revised = payload.concept_revised
    if payload.pyqs_completed is not None:
        prog.pyqs_completed = payload.pyqs_completed
    if payload.topic_test_completed is not None:
        prog.topic_test_completed = payload.topic_test_completed
    if payload.notes is not None:
        prog.notes = payload.notes

    db.commit()
    db.refresh(prog)

    steps_done = int(prog.concept_revised) + int(prog.pyqs_completed) + int(prog.topic_test_completed)
    return SyllabusTopicOut(
        id=topic.id,
        subject_id=topic.subject_id,
        name=topic.name,
        slug=topic.slug,
        display_order=topic.display_order,
        concept_revised=prog.concept_revised,
        pyqs_completed=prog.pyqs_completed,
        topic_test_completed=prog.topic_test_completed,
        notes=prog.notes,
        completion_percent=round((steps_done / 3.0) * 100.0, 1),
    )
