import re
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import LectureNote, StudyLog, Subject, Test, User, VideoLecture, VideoProgress
from app.schemas.schemas import (
    LectureFrameCaptureOut,
    LectureNoteCreate,
    LectureNoteFromFrameRequest,
    LectureNoteOut,
    LectureNotesCollectionOut,
    LectureNotesGenerateRequest,
    LectureNoteUpdate,
    LectureOut,
    LectureUrlUpdate,
    VideoOverviewStats,
    VideoProgressUpdate,
)
from app.services.lecture_notes_engine import (
    capture_note_from_screen_frame,
    generate_and_store_lecture_notes,
)
from app.services.notes_pdf_exporter import build_lecture_notes_pdf

router = APIRouter(prefix="/lectures", tags=["lectures"])


def extract_youtube_video_id(url: str) -> Optional[str]:
    patterns = [
        r"(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([A-Za-z0-9_-]{11})",
        r"^([A-Za-z0-9_-]{11})$",
    ]
    for pat in patterns:
        m = re.search(pat, url.strip())
        if m:
            return m.group(1)
    return None


def _build_lecture_out(
    lec: VideoLecture,
    subj: Subject,
    prog: Optional[VideoProgress],
    test: Optional[Test],
) -> LectureOut:
    watched_sec = prog.watched_seconds if prog else 0
    last_pos = prog.last_position_seconds if prog else 0
    pct = round(float(prog.watched_percentage), 1) if prog else 0.0
    status = prog.status if prog else "not_started"
    completed = status == "completed"

    return LectureOut(
        id=lec.id,
        subject_id=lec.subject_id,
        subject_name=subj.name,
        subject_code=subj.code,
        topic_id=lec.topic_id,
        title=lec.title,
        instructor=lec.instructor,
        youtube_url=lec.youtube_url,
        youtube_video_id=lec.youtube_video_id,
        duration_seconds=lec.duration_seconds,
        is_custom_url_slot=lec.is_custom_url_slot,
        url_verified=lec.url_verified,
        unlock_test_slug=lec.unlock_test_slug,
        unlocked_test_id=test.id if test else None,
        unlocked_test_unlocked=completed,
        watched_seconds=watched_sec,
        last_position_seconds=last_pos,
        watched_percentage=pct,
        status=status,
        completed_manually=bool(prog.completed_manually) if prog else False,
        last_watched_at=prog.last_watched_at if prog else None,
        completed_at=prog.completed_at if prog else None,
    )


@router.get("", response_model=VideoOverviewStats)
def list_lectures(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lectures = db.query(VideoLecture).order_by(VideoLecture.display_order).all()
    subjects = {s.id: s for s in db.query(Subject).all()}
    progs = {
        p.lecture_id: p
        for p in db.query(VideoProgress).filter(VideoProgress.user_id == current_user.id).all()
    }
    tests = {
        t.slug: t for t in db.query(Test).filter(Test.slug.isnot(None)).all()
    }

    lecture_outs = []
    total_duration = 0
    total_watched = 0
    completed_count = 0

    for lec in lectures:
        prog = progs.get(lec.id)
        subj = subjects[lec.subject_id]
        test = tests.get(lec.unlock_test_slug)
        out = _build_lecture_out(lec, subj, prog, test)
        lecture_outs.append(out)

        if lec.duration_seconds > 0:
            total_duration += lec.duration_seconds
            total_watched += min(out.watched_seconds, lec.duration_seconds)
        if out.status == "completed":
            completed_count += 1

    overall_pct = round((total_watched / total_duration) * 100.0, 1) if total_duration > 0 else 0.0
    total_remaining = max(0, total_duration - total_watched)

    return VideoOverviewStats(
        overall_completion_percent=overall_pct,
        total_duration_seconds=total_duration,
        total_watched_seconds=total_watched,
        total_remaining_seconds=total_remaining,
        completed_lectures=completed_count,
        pending_lectures=len(lectures) - completed_count,
        total_lectures=len(lectures),
        lectures=lecture_outs,
    )


@router.patch("/{lecture_id}/url", response_model=LectureOut)
def update_lecture_url(
    lecture_id: int,
    payload: LectureUrlUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")

    vid = extract_youtube_video_id(payload.youtube_url)
    if not vid:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL or 11-character video ID.")

    lec.youtube_url = f"https://www.youtube.com/watch?v={vid}"
    lec.youtube_video_id = vid
    lec.url_verified = True
    if payload.instructor is not None:
        lec.instructor = payload.instructor
    if payload.duration_seconds is not None and payload.duration_seconds > 0:
        lec.duration_seconds = payload.duration_seconds

    db.commit()
    db.refresh(lec)

    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()
    # If user already has notes for this lecture, re-align/regenerate them to the new video
    has_notes = (
        db.query(LectureNote.id)
        .filter(LectureNote.user_id == current_user.id, LectureNote.lecture_id == lecture_id)
        .first()
    )
    if has_notes:
        generate_and_store_lecture_notes(db, current_user.id, lec, subj, force_regenerate=True)

    prog = (
        db.query(VideoProgress)
        .filter(VideoProgress.user_id == current_user.id, VideoProgress.lecture_id == lecture_id)
        .first()
    )
    test = db.query(Test).filter(Test.slug == lec.unlock_test_slug).first()
    return _build_lecture_out(lec, subj, prog, test)


@router.patch("/{lecture_id}/progress", response_model=LectureOut)
def update_lecture_progress(
    lecture_id: int,
    payload: VideoProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")

    prog = (
        db.query(VideoProgress)
        .filter(VideoProgress.user_id == current_user.id, VideoProgress.lecture_id == lecture_id)
        .first()
    )
    if not prog:
        prog = VideoProgress(user_id=current_user.id, lecture_id=lecture_id)
        db.add(prog)

    now = datetime.now(timezone.utc)
    added_study_seconds = 0

    if payload.delta_seconds is not None and payload.delta_seconds > 0:
        prog.watched_seconds = (prog.watched_seconds or 0) + payload.delta_seconds
        added_study_seconds = payload.delta_seconds

    if payload.watched_seconds is not None:
        if payload.watched_seconds > (prog.watched_seconds or 0):
            added_study_seconds = max(added_study_seconds, payload.watched_seconds - (prog.watched_seconds or 0))
        prog.watched_seconds = payload.watched_seconds

    if payload.last_position_seconds is not None:
        prog.last_position_seconds = payload.last_position_seconds

    if payload.manual_percentage is not None:
        pct = max(0.0, min(100.0, float(payload.manual_percentage)))
        prog.watched_percentage = round(pct, 2)
        if lec.duration_seconds > 0:
            new_watched = int(round((pct / 100.0) * lec.duration_seconds))
            if new_watched > (prog.watched_seconds or 0):
                added_study_seconds = max(added_study_seconds, new_watched - (prog.watched_seconds or 0))
            prog.watched_seconds = new_watched
            prog.last_position_seconds = new_watched
    else:
        if lec.duration_seconds > 0:
            prog.watched_seconds = min(prog.watched_seconds or 0, lec.duration_seconds)
            prog.watched_percentage = round((prog.watched_seconds / lec.duration_seconds) * 100.0, 2)

    if payload.mark_completed is True:
        prog.status = "completed"
        prog.completed_manually = True
        prog.completed_at = prog.completed_at or now
        prog.watched_percentage = 100.0
        if lec.duration_seconds > 0:
            prog.watched_seconds = lec.duration_seconds
    elif payload.mark_completed is False:
        prog.completed_manually = False
        prog.completed_at = None
        prog.status = "in_progress" if (prog.watched_seconds or 0) > 0 else "not_started"
    else:
        if (prog.watched_percentage or 0.0) >= 95.0:
            prog.status = "completed"
            prog.completed_at = prog.completed_at or now
        elif (prog.watched_seconds or 0) > 0 or (prog.watched_percentage or 0.0) > 0:
            prog.status = "in_progress"
        else:
            prog.status = "not_started"

    # Do not count merely opening a video as completing it; only update timestamp on actual watch/manual progress
    if added_study_seconds > 0 or payload.mark_completed is not None or payload.manual_percentage is not None or payload.last_position_seconds:
        prog.last_watched_at = now

    if added_study_seconds > 0:
        today = now.date()
        log = (
            db.query(StudyLog)
            .filter(StudyLog.user_id == current_user.id, StudyLog.study_date == today)
            .first()
        )
        if not log:
            log = StudyLog(user_id=current_user.id, study_date=today, video_seconds=0, practice_seconds=0, mock_seconds=0)
            db.add(log)
        log.video_seconds = (log.video_seconds or 0) + added_study_seconds

    db.commit()
    db.refresh(prog)

    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()
    test = db.query(Test).filter(Test.slug == lec.unlock_test_slug).first()
    return _build_lecture_out(lec, subj, prog, test)


@router.post("/{lecture_id}/reset", response_model=LectureOut)
def reset_lecture_progress(
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")

    prog = (
        db.query(VideoProgress)
        .filter(VideoProgress.user_id == current_user.id, VideoProgress.lecture_id == lecture_id)
        .first()
    )
    if prog:
        prog.watched_seconds = 0
        prog.last_position_seconds = 0
        prog.watched_percentage = 0.0
        prog.status = "not_started"
        prog.completed_manually = False
        prog.last_watched_at = None
        prog.completed_at = None
        db.commit()
        db.refresh(prog)

    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()
    test = db.query(Test).filter(Test.slug == lec.unlock_test_slug).first()
    return _build_lecture_out(lec, subj, prog, test)


def _build_notes_collection(
    lec: VideoLecture,
    subj: Subject,
    notes: List[LectureNote],
    generation_mode: str,
) -> LectureNotesCollectionOut:
    counts = {"formula": 0, "trick": 0, "remember": 0, "trap": 0, "comparison": 0}
    for n in notes:
        if n.category in counts:
            counts[n.category] += 1
    return LectureNotesCollectionOut(
        lecture_id=lec.id,
        lecture_title=lec.title,
        subject_code=subj.code,
        subject_name=subj.name,
        total_notes=len(notes),
        formula_count=counts["formula"],
        trick_count=counts["trick"],
        remember_count=counts["remember"],
        trap_count=counts["trap"],
        comparison_count=counts["comparison"],
        generation_mode=generation_mode,
        notes=[LectureNoteOut.model_validate(n) for n in notes],
    )


@router.get("/{lecture_id}/notes", response_model=LectureNotesCollectionOut)
def get_lecture_notes(
    lecture_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")
    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()
    notes, mode = generate_and_store_lecture_notes(db, current_user.id, lec, subj, force_regenerate=False)
    return _build_notes_collection(lec, subj, notes, mode)


@router.post("/{lecture_id}/notes/generate", response_model=LectureNotesCollectionOut)
def generate_lecture_notes(
    lecture_id: int,
    payload: LectureNotesGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")
    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()
    notes, mode = generate_and_store_lecture_notes(
        db, current_user.id, lec, subj, force_regenerate=payload.force_regenerate
    )
    return _build_notes_collection(lec, subj, notes, mode)


@router.post("/{lecture_id}/notes/from-frame", response_model=LectureFrameCaptureOut)
def capture_lecture_note_from_frame(
    lecture_id: int,
    payload: LectureNoteFromFrameRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")
    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()

    created, reason, note = capture_note_from_screen_frame(
        db=db,
        user_id=current_user.id,
        lecture=lec,
        subject=subj,
        timestamp_seconds=payload.timestamp_seconds,
        image_data_url=payload.image_data_url,
        ocr_text=payload.ocr_text,
        vision_api_key=payload.vision_api_key,
        vision_provider=payload.vision_provider,
        force_capture=payload.force_capture,
    )
    return LectureFrameCaptureOut(
        created=created,
        reason=reason,
        note=LectureNoteOut.model_validate(note) if note else None,
    )


@router.post("/{lecture_id}/notes", response_model=LectureNoteOut, status_code=201)
def create_lecture_note(
    lecture_id: int,
    payload: LectureNoteCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")

    note = LectureNote(
        user_id=current_user.id,
        lecture_id=lecture_id,
        topic_name=payload.topic_name.strip(),
        category=payload.category,
        title=payload.title.strip(),
        content=payload.content.strip(),
        highlight_formula=payload.highlight_formula.strip() if payload.highlight_formula else None,
        timestamp_seconds=payload.timestamp_seconds,
        source_type="user_custom",
        is_starred=payload.is_starred,
        display_order=999,
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return LectureNoteOut.model_validate(note)


@router.patch("/{lecture_id}/notes/{note_id}", response_model=LectureNoteOut)
def update_lecture_note(
    lecture_id: int,
    note_id: str,
    payload: LectureNoteUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = (
        db.query(LectureNote)
        .filter(
            LectureNote.id == note_id,
            LectureNote.lecture_id == lecture_id,
            LectureNote.user_id == current_user.id,
        )
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Lecture note not found.")

    if payload.topic_name is not None:
        note.topic_name = payload.topic_name.strip()
    if payload.category is not None:
        note.category = payload.category
    if payload.title is not None:
        note.title = payload.title.strip()
    if payload.content is not None:
        note.content = payload.content.strip()
    if payload.highlight_formula is not None:
        note.highlight_formula = payload.highlight_formula.strip() or None
    if payload.timestamp_seconds is not None:
        note.timestamp_seconds = payload.timestamp_seconds
    if payload.is_starred is not None:
        note.is_starred = payload.is_starred

    db.commit()
    db.refresh(note)
    return LectureNoteOut.model_validate(note)


@router.delete("/{lecture_id}/notes/{note_id}")
def delete_lecture_note(
    lecture_id: int,
    note_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    note = (
        db.query(LectureNote)
        .filter(
            LectureNote.id == note_id,
            LectureNote.lecture_id == lecture_id,
            LectureNote.user_id == current_user.id,
        )
        .first()
    )
    if not note:
        raise HTTPException(status_code=404, detail="Lecture note not found.")
    db.delete(note)
    db.commit()
    return {"deleted": True, "id": note_id}


@router.get("/{lecture_id}/notes/pdf")
def download_lecture_notes_pdf(
    lecture_id: int,
    scope: str = Query(default="all", pattern="^(all|watched)$"),
    max_seconds: Optional[int] = Query(default=None, ge=0),
    category: Optional[str] = Query(default=None),
    starred_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lec = db.query(VideoLecture).filter(VideoLecture.id == lecture_id).first()
    if not lec:
        raise HTTPException(status_code=404, detail="Video lecture not found.")
    subj = db.query(Subject).filter(Subject.id == lec.subject_id).first()

    notes, _ = generate_and_store_lecture_notes(db, current_user.id, lec, subj, force_regenerate=False)

    scope_label = "Complete Lecture Notes"
    if scope == "watched":
        cutoff = max_seconds
        include_all_completed = False
        if cutoff is None:
            prog = (
                db.query(VideoProgress)
                .filter(VideoProgress.user_id == current_user.id, VideoProgress.lecture_id == lecture_id)
                .first()
            )
            if prog and prog.status == "completed":
                include_all_completed = True
            cutoff = max(prog.last_position_seconds or 0, prog.watched_seconds or 0) if prog else 0
        if include_all_completed:
            scope_label = "Completed Lecture Notes"
        else:
            notes = [n for n in notes if n.timestamp_seconds <= cutoff or n.source_type == "user_custom"]
            h = cutoff // 3600
            m = (cutoff % 3600) // 60
            s = cutoff % 60
            scope_label = f"Captured up to {h:02d}:{m:02d}:{s:02d}"

    if category and category != "all":
        notes = [n for n in notes if n.category == category]
        scope_label += f" ({category.title()}s)"

    if starred_only:
        notes = [n for n in notes if n.is_starred]
        scope_label += " (Pinned Only)"

    pdf_bytes = build_lecture_notes_pdf(lec, subj, notes, scope_label=scope_label)
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", f"{subj.code}_{lec.title}").strip("_")
    filename = f"GATE_Short_Notes_{safe_slug}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
