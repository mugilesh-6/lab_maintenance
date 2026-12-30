import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

logger = logging.getLogger("labpulse.errors")


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.detail, "detail": exc.detail},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError):
        messages = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
            msg = err.get("msg", "Invalid value")
            messages.append(f"{loc}: {msg}" if loc else msg)
        combined = " | ".join(messages) if messages else "Invalid request payload."
        return JSONResponse(
            status_code=422,
            content={"error": combined, "detail": combined, "fields": exc.errors()},
        )

    @app.exception_handler(IntegrityError)
    async def integrity_exception_handler(_: Request, exc: IntegrityError):
        msg = str(exc.orig).lower()
        logger.warning("Database integrity error: %s", msg)
        if "ex_reservations_no_overlap" in msg:
            detail = "This computer is already reserved during the selected time slot. Please choose another time or workstation."
            status_code = 409
        elif "uq_active_complaint_computer_category" in msg:
            detail = "An active complaint already exists for this computer and fault category."
            status_code = 409
        elif "unique" in msg or "duplicate" in msg:
            detail = "A record with the same unique identifier already exists."
            status_code = 409
        elif "foreign key" in msg:
            detail = "Referenced record does not exist or cannot be removed while dependent records exist."
            status_code = 400
        elif "check" in msg:
            detail = "Submitted value violates database integrity rules."
            status_code = 400
        else:
            detail = "Database integrity constraint violation."
            status_code = 409
        return JSONResponse(status_code=status_code, content={"error": detail, "detail": detail})

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=500,
            content={
                "error": "An unexpected internal server error occurred.",
                "detail": "An unexpected internal server error occurred.",
            },
        )
