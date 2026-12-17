import re
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import StudyLog, Subject, Test, User, VideoLecture, VideoProgress
from app.schemas.schemas import (
    LectureOut,
    LectureUrlUpdate,
    VideoOverviewStats,
    VideoProgressUpdate,
)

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
