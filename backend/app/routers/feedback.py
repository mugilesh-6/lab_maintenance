from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.database.session import get_db
from app.models import Complaint, ComplaintStatus, Feedback, TechnicianAssignment, User, UserRole
from app.schemas import FeedbackCreate, FeedbackOut
from app.services.audit import log_audit
from app.services.serializers import serialize_feedback
from app.utils.deps import get_client_ip, get_current_user

router = APIRouter(prefix="/feedback", tags=["Feedback"])


@router.get("", response_model=List[FeedbackOut])
def list_feedback(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stmt = select(Feedback).options(
        joinedload(Feedback.student), joinedload(Feedback.technician)
    )
    if current_user.role == UserRole.STUDENT.value:
        stmt = stmt.where(Feedback.student_id == current_user.id)
    elif current_user.role == UserRole.TECHNICIAN.value:
        stmt = stmt.where(Feedback.technician_id == current_user.id)
    rows = db.scalars(stmt.order_by(Feedback.created_at.desc())).all()
    return [FeedbackOut(**serialize_feedback(f)) for f in rows]


@router.get("/stats")
def feedback_stats(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.execute(
        select(
            User.id,
            User.full_name,
            func.count(Feedback.id).label("count"),
            func.avg(Feedback.rating).label("avg_rating"),
        )
        .join(Feedback, Feedback.technician_id == User.id)
        .group_by(User.id, User.full_name)
        .order_by(func.avg(Feedback.rating).desc())
    ).all()
    return [
        {
            "technician_id": r.id,
            "technician_name": r.full_name,
            "feedback_count": int(r.count),
            "average_rating": round(float(r.avg_rating or 0), 2),
        }
        for r in rows
    ]


@router.post("", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    complaint = db.scalar(
        select(Complaint)
        .options(joinedload(Complaint.assignments))
        .where(Complaint.id == payload.complaint_id)
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found.")
    if current_user.role == UserRole.STUDENT.value and complaint.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only submit feedback for your own complaints.")
    if complaint.status not in (ComplaintStatus.RESOLVED.value, ComplaintStatus.CLOSED.value):
        raise HTTPException(
            status_code=400,
            detail="Feedback can only be submitted after the complaint has been RESOLVED or CLOSED.",
        )

    existing = db.scalar(select(Feedback).where(Feedback.complaint_id == complaint.id))
    if existing:
        raise HTTPException(status_code=409, detail="Feedback has already been submitted for this complaint.")

    tech_assignment = next(
        (a for a in (complaint.assignments or []) if a.status in ("COMPLETED", "ACCEPTED")),
        None,
    )
    fb = Feedback(
        complaint_id=complaint.id,
        student_id=current_user.id,
        technician_id=tech_assignment.technician_id if tech_assignment else None,
        rating=payload.rating,
        comments=payload.comments.strip() if payload.comments else None,
        issue_resolved=payload.issue_resolved,
    )
    db.add(fb)
    db.flush()
    log_audit(
        db,
        user_id=current_user.id,
        action="FEEDBACK_SUBMITTED",
        entity_type="FEEDBACK",
        entity_id=fb.id,
        summary=f"Submitted {fb.rating}/5 rating for {complaint.reference_code}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    loaded = db.scalar(
        select(Feedback)
        .options(joinedload(Feedback.student), joinedload(Feedback.technician))
        .where(Feedback.id == fb.id)
    )
    return FeedbackOut(**serialize_feedback(loaded))
