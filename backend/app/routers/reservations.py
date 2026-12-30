from datetime import date, datetime, time, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import and_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database.session import get_db
from app.models import Computer, Laboratory, Reservation, User, UserRole
from app.schemas import ReservationCancelRequest, ReservationCreate, ReservationOut
from app.services.audit import create_notification, log_audit
from app.services.intelligence import expire_stale_reservations
from app.services.serializers import serialize_reservation
from app.services.ws_manager import ws_manager
from app.utils.deps import get_client_ip, get_current_user
from app.utils.security import generate_reference_code

router = APIRouter(prefix="/reservations", tags=["Reservations"])


def _parse_slot_utc(res_date: date, start_str: str, end_str: str, tz_offset_minutes: int) -> tuple[datetime, datetime]:
    sh, sm = map(int, start_str.split(":"))
    eh, em = map(int, end_str.split(":"))
    start_naive = datetime.combine(res_date, time(sh, sm))
    end_naive = datetime.combine(res_date, time(eh, em))
    # JavaScript getTimezoneOffset() returns UTC - local in minutes (e.g. IST = -330)
    delta = timedelta(minutes=tz_offset_minutes)
    start_utc = (start_naive + delta).replace(tzinfo=timezone.utc)
    end_utc = (end_naive + delta).replace(tzinfo=timezone.utc)
    return start_utc, end_utc


@router.get("", response_model=List[ReservationOut])
def list_reservations(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    computer_id: Optional[int] = Query(default=None),
    reservation_date: Optional[date] = Query(default=None),
    mine_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expire_stale_reservations(db)
    stmt = select(Reservation).options(
        joinedload(Reservation.student),
        joinedload(Reservation.computer).joinedload(Computer.laboratory),
    )
    if current_user.role == UserRole.STUDENT.value or mine_only:
        stmt = stmt.where(Reservation.student_id == current_user.id)
    if status_filter:
        stmt = stmt.where(Reservation.status == status_filter.upper())
    if computer_id is not None:
        stmt = stmt.where(Reservation.computer_id == computer_id)
    if reservation_date is not None:
        stmt = stmt.where(Reservation.reservation_date == reservation_date)

    rows = db.scalars(stmt.order_by(Reservation.start_at.desc())).all()
    return [ReservationOut(**serialize_reservation(r)) for r in rows]


@router.post("", response_model=ReservationOut, status_code=status.HTTP_201_CREATED)
def create_reservation(
    payload: ReservationCreate,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    expire_stale_reservations(db)

    start_at, end_at = _parse_slot_utc(
        payload.reservation_date, payload.start_time, payload.end_time, payload.tz_offset_minutes
    )
    now = datetime.now(timezone.utc)
    if end_at <= start_at:
        raise HTTPException(status_code=400, detail="End time must be later than start time.")
    if start_at < now - timedelta(minutes=2):
        raise HTTPException(status_code=400, detail="Cannot create a reservation in the past.")
    duration_hours = (end_at - start_at).total_seconds() / 3600.0
    if duration_hours > settings.RESERVATION_MAX_DURATION_HOURS:
        raise HTTPException(
            status_code=400,
            detail=f"Reservation duration cannot exceed {settings.RESERVATION_MAX_DURATION_HOURS} hours.",
        )

    # Row-level lock on the computer prevents race conditions alongside PostgreSQL btree_gist EXCLUDE
    pc = db.scalar(
        select(Computer)
        .options(joinedload(Computer.laboratory))
        .where(Computer.id == payload.computer_id)
        .with_for_update()
    )
    if not pc or not pc.is_active:
        raise HTTPException(status_code=404, detail="Selected computer does not exist or is inactive.")

    lab = db.get(Laboratory, pc.laboratory_id)
    if not lab or lab.status != "ACTIVE":
        raise HTTPException(
            status_code=400,
            detail="This laboratory is currently closed or under maintenance and cannot be booked.",
        )

    if pc.status == "FAULTY":
        raise HTTPException(
            status_code=400,
            detail=f"{pc.computer_code} is currently marked FAULTY and cannot be reserved.",
        )
    if pc.status == "UNDER_MAINTENANCE":
        raise HTTPException(
            status_code=400,
            detail=f"{pc.computer_code} is currently UNDER_MAINTENANCE and cannot be reserved.",
        )
    if pc.status == "OFFLINE":
        raise HTTPException(
            status_code=400,
            detail=f"{pc.computer_code} is currently OFFLINE and cannot be reserved.",
        )

    # Application-layer conflict check (paired with DB EXCLUDE USING gist constraint)
    conflict = db.scalar(
        select(Reservation).where(
            Reservation.computer_id == pc.id,
            Reservation.status.in_(["CONFIRMED", "ACTIVE"]),
            and_(Reservation.start_at < end_at, Reservation.end_at > start_at),
        )
    )
    if conflict:
        raise HTTPException(
            status_code=409,
            detail=(
                f"{pc.computer_code} is already booked from {conflict.start_time} to {conflict.end_time} "
                f"on {conflict.reservation_date.isoformat()}."
            ),
        )

    res = Reservation(
        reservation_code=generate_reference_code("RES"),
        student_id=current_user.id,
        computer_id=pc.id,
        reservation_date=payload.reservation_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        start_at=start_at,
        end_at=end_at,
        purpose=payload.purpose.strip() if payload.purpose else None,
        status="ACTIVE" if start_at <= now < end_at else "CONFIRMED",
    )
    db.add(res)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Concurrent booking conflict: this workstation was just reserved for an overlapping slot.",
        )

    create_notification(
        db,
        user_id=current_user.id,
        title=f"Reservation Confirmed: {res.reservation_code}",
        message=f"Booked {pc.computer_code} on {res.reservation_date.isoformat()} ({res.start_time}–{res.end_time}).",
        notification_type="RESERVATION",
        related_entity_type="RESERVATION",
        related_entity_id=res.id,
    )
    log_audit(
        db,
        user_id=current_user.id,
        action="RESERVATION_CREATED",
        entity_type="RESERVATION",
        entity_id=res.reservation_code,
        summary=f"Reserved {pc.computer_code} for {res.reservation_date} {res.start_time}-{res.end_time}",
        ip_address=get_client_ip(request),
    )
    db.commit()

    loaded = db.scalar(
        select(Reservation)
        .options(joinedload(Reservation.student), joinedload(Reservation.computer).joinedload(Computer.laboratory))
        .where(Reservation.id == res.id)
    )
    ws_manager.broadcast_sync(
        "reservation_updated",
        {"reservation_id": res.id, "computer_id": pc.id, "status": res.status},
    )
    return ReservationOut(**serialize_reservation(loaded))


@router.post("/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_reservation(
    reservation_id: int,
    payload: ReservationCancelRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    res = db.scalar(
        select(Reservation)
        .options(joinedload(Reservation.student), joinedload(Reservation.computer).joinedload(Computer.laboratory))
        .where(Reservation.id == reservation_id)
    )
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found.")

    if current_user.role == UserRole.STUDENT.value and res.student_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to cancel another student's reservation.",
        )
    if res.status not in ("CONFIRMED", "ACTIVE"):
        raise HTTPException(status_code=400, detail=f"Cannot cancel a reservation with status '{res.status}'.")

    now = datetime.now(timezone.utc)
    if current_user.role == UserRole.STUDENT.value and res.status == "CONFIRMED":
        if res.start_at - now < timedelta(minutes=settings.RESERVATION_MIN_CANCEL_MINUTES):
            raise HTTPException(
                status_code=400,
                detail=f"Students must cancel at least {settings.RESERVATION_MIN_CANCEL_MINUTES} minutes before the slot starts.",
            )

    res.status = "CANCELLED"
    res.cancellation_reason = payload.reason.strip() if payload.reason else "Cancelled by user."
    res.cancelled_at = now

    log_audit(
        db,
        user_id=current_user.id,
        action="RESERVATION_CANCELLED",
        entity_type="RESERVATION",
        entity_id=res.reservation_code,
        summary=f"Cancelled reservation {res.reservation_code}",
        details={"reason": res.cancellation_reason},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(res)
    ws_manager.broadcast_sync(
        "reservation_updated",
        {"reservation_id": res.id, "computer_id": res.computer_id, "status": "CANCELLED"},
    )
    return ReservationOut(**serialize_reservation(res))
