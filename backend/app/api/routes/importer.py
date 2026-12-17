from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.models import PYQImportBatch, PYQStagedQuestion, Subject, User
from app.schemas.schemas import StagedQuestionUpdate
from app.services.importer import create_import_batch_from_pdfs, publish_staged_question
from app.services.seed_data import _ensure_lecture_unlock_tests

router = APIRouter(prefix="/importer", tags=["importer"])


@router.get("/batches")
def list_batches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batches = db.query(PYQImportBatch).order_by(PYQImportBatch.created_at.desc()).all()
    return [
        {
            "id": b.id,
            "exam_year": b.exam_year,
            "paper_set": b.paper_set,
            "question_pdf_filename": b.question_pdf_filename,
            "answer_key_pdf_filename": b.answer_key_pdf_filename,
            "source_url": b.source_url,
            "status": b.status,
            "total_extracted": b.total_extracted,
            "flagged_count": b.flagged_count,
            "created_at": b.created_at,
        }
        for b in batches
    ]


@router.post("/upload")
async def upload_official_pdfs(
    exam_year: int = Form(..., ge=2007, le=2027),
    paper_set: str = Form(default="CS"),
    source_url: Optional[str] = Form(default=None),
    question_pdf: UploadFile = File(...),
    answer_key_pdf: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not question_pdf.filename or not question_pdf.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Question paper must be a PDF file.")
    q_bytes = await question_pdf.read()
    ak_bytes = await answer_key_pdf.read() if answer_key_pdf else None

    batch = create_import_batch_from_pdfs(
        db=db,
        user_id=current_user.id,
        exam_year=exam_year,
        paper_set=paper_set.upper(),
        question_pdf_bytes=q_bytes,
        question_pdf_filename=question_pdf.filename,
        answer_key_pdf_bytes=ak_bytes,
        answer_key_pdf_filename=answer_key_pdf.filename if answer_key_pdf else None,
        source_url=source_url,
    )
    return {
        "batch_id": batch.id,
        "exam_year": batch.exam_year,
        "paper_set": batch.paper_set,
        "total_extracted": batch.total_extracted,
        "flagged_count": batch.flagged_count,
        "status": batch.status,
    }


@router.get("/batches/{batch_id}/questions")
def get_staged_questions(
    batch_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = db.query(PYQImportBatch).filter(PYQImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")

    staged = (
        db.query(PYQStagedQuestion)
        .filter(PYQStagedQuestion.batch_id == batch_id)
        .order_by(PYQStagedQuestion.created_at.asc())
        .all()
    )
    return {
        "batch": {
            "id": batch.id,
            "exam_year": batch.exam_year,
            "paper_set": batch.paper_set,
            "status": batch.status,
            "total_extracted": batch.total_extracted,
            "flagged_count": batch.flagged_count,
        },
        "questions": [
            {
                "id": s.id,
                "question_number": s.question_number,
                "question_type": s.question_type,
                "marks": s.marks,
                "subject_id": s.subject_id,
                "topic_id": s.topic_id,
                "question_text": s.question_text,
                "options": s.options,
                "extracted_answer": s.extracted_answer,
                "image_paths": s.image_paths,
                "extraction_confidence": s.extraction_confidence,
                "validation_errors": s.validation_errors,
                "review_status": s.review_status,
            }
            for s in staged
        ],
    }


@router.patch("/staged/{staged_id}")
def update_staged_question(
    staged_id: str,
    payload: StagedQuestionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.query(PYQStagedQuestion).filter(PYQStagedQuestion.id == staged_id).first()
    if not s:
        raise HTTPException(status_code=404, detail="Staged question not found.")

    if payload.question_number is not None:
        s.question_number = payload.question_number
    if payload.question_type is not None:
        s.question_type = payload.question_type
    if payload.marks is not None:
        s.marks = payload.marks
    if payload.subject_id is not None:
        s.subject_id = payload.subject_id
    if payload.topic_id is not None:
        s.topic_id = payload.topic_id
    if payload.question_text is not None:
        s.question_text = payload.question_text
    if payload.options is not None:
        s.options = [o.model_dump() for o in payload.options]
    if payload.extracted_answer is not None:
        s.extracted_answer = payload.extracted_answer
    if payload.review_status is not None:
        s.review_status = payload.review_status

    # Re-evaluate validation errors after manual fix
    errs = []
    if s.extracted_answer is None:
        errs.append("Missing verified official answer.")
    if not s.subject_id:
        errs.append("Missing syllabus subject.")
    s.validation_errors = errs
    db.commit()
    db.refresh(s)
    return {"id": s.id, "review_status": s.review_status, "validation_errors": s.validation_errors}


@router.post("/batches/{batch_id}/publish")
def publish_approved_questions(
    batch_id: str,
    publish_all_valid: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = db.query(PYQImportBatch).filter(PYQImportBatch.id == batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Import batch not found.")

    staged_list = db.query(PYQStagedQuestion).filter(PYQStagedQuestion.batch_id == batch_id).all()
    published = 0
    errors = []

    for s in staged_list:
        if s.review_status == "published" or s.review_status == "rejected":
            continue
        eligible = s.review_status == "approved" or (publish_all_valid and not s.validation_errors)
        if not eligible:
            continue
        try:
            publish_staged_question(db, s, batch)
            published += 1
        except ValueError as exc:
            errors.append({"question_number": s.question_number, "error": str(exc)})

    remaining = (
        db.query(PYQStagedQuestion)
        .filter(PYQStagedQuestion.batch_id == batch_id, PYQStagedQuestion.review_status.in_(["pending", "approved"]))
        .count()
    )
    batch.status = "published" if remaining == 0 else "partially_published"
    db.commit()

    subjects_by_code = {s.code: s for s in db.query(Subject).all()}
    _ensure_lecture_unlock_tests(db, subjects_by_code)

    return {"published_count": published, "errors": errors, "batch_status": batch.status}
