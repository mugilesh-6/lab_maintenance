from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import TechnicianAssignment, User, UserRole
from app.schemas import AdminUserCreateRequest, AdminUserUpdateRequest, UserOut
from app.services.audit import log_audit
from app.utils.deps import get_client_ip, require_roles
from app.utils.security import hash_password

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/technicians", response_model=List[dict])
def list_technicians(
    active_only: bool = Query(default=True),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT, UserRole.TECHNICIAN)),
    db: Session = Depends(get_db),
):
    stmt = select(User).where(User.role == UserRole.TECHNICIAN.value)
    if active_only:
        stmt = stmt.where(User.is_active.is_(True))
    techs = db.scalars(stmt.order_by(User.full_name)).all()

    results = []
    for t in techs:
        active_tasks = db.scalar(
            select(func.count(TechnicianAssignment.id)).where(
                TechnicianAssignment.technician_id == t.id,
                TechnicianAssignment.status.in_(["PENDING", "ACCEPTED"]),
            )
        ) or 0
        completed_tasks = db.scalar(
            select(func.count(TechnicianAssignment.id)).where(
                TechnicianAssignment.technician_id == t.id,
                TechnicianAssignment.status == "COMPLETED",
            )
        ) or 0
        results.append(
            {
                "id": t.id,
                "full_name": t.full_name,
                "email": t.email,
                "phone": t.phone,
                "department": t.department,
                "specialization": t.specialization,
                "is_active": t.is_active,
                "active_assignments": int(active_tasks),
                "completed_assignments": int(completed_tasks),
            }
        )
    return results


@router.get("", response_model=List[UserOut])
def list_users(
    role: Optional[str] = Query(default=None),
    is_active: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role.upper())
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.identifier_code.ilike(term),
                User.department.ilike(term),
            )
        )
    return [UserOut.model_validate(u) for u in db.scalars(stmt.order_by(User.created_at.desc())).all()]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreateRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email,
        phone=payload.phone,
        password_hash=hash_password(payload.password),
        role=payload.role.value,
        department=payload.department,
        identifier_code=payload.identifier_code,
        specialization=payload.specialization,
        is_active=True,
    )
    db.add(user)
    db.flush()
    log_audit(
        db,
        user_id=admin.id,
        action="ADMIN_CREATED_USER",
        entity_type="USER",
        entity_id=user.id,
        summary=f"Created {user.role} user {user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdateRequest,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    if user.id == admin.id and payload.is_active is False:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own administrator account.")

    for field in ("full_name", "phone", "department", "identifier_code", "specialization", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(user, field, val.strip() if isinstance(val, str) else val)
    if payload.role is not None:
        user.role = payload.role.value

    log_audit(
        db,
        user_id=admin.id,
        action="ADMIN_UPDATED_USER",
        entity_type="USER",
        entity_id=user.id,
        summary=f"Updated user {user.email} (active={user.is_active}, role={user.role})",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/{user_id}/toggle-active", response_model=UserOut)
def toggle_user_active(
    user_id: int,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own administrator account.")

    user.is_active = not user.is_active
    log_audit(
        db,
        user_id=admin.id,
        action="USER_STATUS_TOGGLED",
        entity_type="USER",
        entity_id=user.id,
        summary=f"{'Activated' if user.is_active else 'Deactivated'} user {user.email}",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)
