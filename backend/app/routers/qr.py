import io
from urllib.parse import urljoin

import qrcode
from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database.session import get_db
from app.models import ACTIVE_COMPLAINT_STATUSES, Complaint, Computer, User, UserRole
from app.utils.deps import require_roles

router = APIRouter(prefix="/qr", tags=["QR Codes"])


def _build_qr_url(qr_token: str) -> str:
    base = settings.PUBLIC_APP_URL.rstrip("/") + "/"
    return urljoin(base, f"qr/{qr_token}")


@router.get("/lookup/{qr_token}")
def lookup_qr_token(qr_token: str, db: Session = Depends(get_db)):
    """Safe read-only lookup for scanned QR codes. Never exposes mutation privileges."""
    pc = db.scalar(
        select(Computer)
        .options(joinedload(Computer.laboratory))
        .where(Computer.qr_token == qr_token, Computer.is_active.is_(True))
    )
    if not pc:
        raise HTTPException(
            status_code=404,
            detail="Invalid or expired QR code. This workstation could not be found in LabPulse.",
        )

    active_count = db.scalar(
        select(func.count(Complaint.id)).where(
            Complaint.computer_id == pc.id,
            Complaint.status.in_(ACTIVE_COMPLAINT_STATUSES),
        )
    ) or 0

    return {
        "computer_id": pc.id,
        "computer_code": pc.computer_code,
        "computer_name": pc.name,
        "status": pc.status,
        "last_status_source": pc.last_status_source,
        "laboratory_id": pc.laboratory_id,
        "laboratory_name": pc.laboratory.name if pc.laboratory else None,
        "laboratory_code": pc.laboratory.lab_code if pc.laboratory else None,
        "building": pc.laboratory.building if pc.laboratory else None,
        "floor": pc.laboratory.floor if pc.laboratory else None,
        "active_complaints": int(active_count),
        "qr_url": _build_qr_url(pc.qr_token),
    }


@router.get("/computer/{computer_id}/image")
def get_computer_qr_png(
    computer_id: int,
    download: bool = False,
    db: Session = Depends(get_db),
):
    """Generates a unique high-contrast PNG QR code containing a safe application URL."""
    pc = db.get(Computer, computer_id)
    if not pc:
        raise HTTPException(status_code=404, detail="Computer not found.")

    url = _build_qr_url(pc.qr_token)
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=3,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F3D31", back_color="#FFFFFF")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="LabPulse-QR-{pc.computer_code}.png"'
    return Response(content=buf.getvalue(), media_type="image/png", headers=headers)


@router.get("/sheet")
def get_qr_sheet(
    laboratory_id: int | None = None,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.LAB_ASSISTANT)),
    db: Session = Depends(get_db),
):
    stmt = select(Computer).options(joinedload(Computer.laboratory)).where(Computer.is_active.is_(True))
    if laboratory_id is not None:
        stmt = stmt.where(Computer.laboratory_id == laboratory_id)
    computers = db.scalars(stmt.order_by(Computer.computer_code)).all()

    return [
        {
            "computer_id": c.id,
            "computer_code": c.computer_code,
            "computer_name": c.name,
            "laboratory_name": c.laboratory.name if c.laboratory else None,
            "laboratory_code": c.laboratory.lab_code if c.laboratory else None,
            "building": c.laboratory.building if c.laboratory else None,
            "floor": c.laboratory.floor if c.laboratory else None,
            "qr_token": c.qr_token,
            "qr_url": _build_qr_url(c.qr_token),
            "image_url": f"/api/v1/qr/computer/{c.id}/image",
            "download_url": f"/api/v1/qr/computer/{c.id}/image?download=true",
        }
        for c in computers
    ]
