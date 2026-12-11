"""The API itself: endpoints, auth, and consistent errors."""
import os
import logging
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app import database as db
from app.schemas import LeaveCreate, LeaveOut

load_dotenv()  # loads values from a local .env file (if present)

app = FastAPI(title="Leave Request API", version="1.0.0")
logger = logging.getLogger(__name__)

# ---------- Consistent errors ----------
# Every error, whatever the cause, looks like:
# {"error": {"code": "...", "message": "...", "details": ...}}
class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details=None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def error_response(status_code, code, message, details=None):
    body = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status_code, content=body)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    details = [
        {
            "field": ".".join(str(p) for p in e["loc"] if p != "body"),
            "message": e["msg"],
        }
        for e in exc.errors()
    ]
    return error_response(422, "VALIDATION_ERROR", "Invalid request data", details)


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(request: Request, exc: StarletteHTTPException):
    return error_response(exc.status_code, "HTTP_ERROR", str(exc.detail))


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.exception("Unexpected server error")
    return error_response(
        500,
        "INTERNAL_SERVER_ERROR",
        "An unexpected server error occurred"
    )

# ---------- Auth (secret comes from an environment variable) ----------
def require_api_key(x_api_key: str | None = Header(default=None)):
    expected = os.getenv("API_KEY")
    if not expected:
        raise AppError(500, "SERVER_MISCONFIGURED", "API_KEY is not set on the server")
    if x_api_key != expected:
        raise AppError(401, "UNAUTHORIZED", "Missing or invalid X-API-Key header")


# ---------- Endpoints ----------
@app.post("/leaves", response_model=LeaveOut, status_code=201,
          dependencies=[Depends(require_api_key)])
def request_leave(payload: LeaveCreate):
    """Create a leave request. It starts as 'pending'."""
    with db.get_connection() as conn:
        return db.create_leave(
            conn, payload.employee_id, payload.start_date, payload.end_date, payload.reason
        )


@app.get("/leaves", response_model=list[LeaveOut], dependencies=[Depends(require_api_key)])
def list_leaves(employee_id: str | None = None):
    with db.get_connection() as conn:
        return db.list_leaves(conn, employee_id)


@app.get("/leaves/{leave_id}", response_model=LeaveOut, dependencies=[Depends(require_api_key)])
def get_leave(leave_id: int):
    with db.get_connection() as conn:
        leave = db.get_leave(conn, leave_id)
    if not leave:
        raise AppError(404, "NOT_FOUND", f"Leave {leave_id} not found")
    return leave


@app.post("/leaves/{leave_id}/approve", response_model=LeaveOut,
          dependencies=[Depends(require_api_key)])
def approve_leave(leave_id: int):
    """Approve a leave. THE BUSINESS RULE: refuse if it overlaps an approved leave
    of the same employee. Approving an already-approved leave is safe (idempotent)."""
    with db.get_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")  # lock DB so two approvals can't race
        leave = db.get_leave(conn, leave_id)
        if not leave:
            raise AppError(404, "NOT_FOUND", f"Leave {leave_id} not found")
        if leave["status"] == "approved":
            return leave
        conflict = db.find_overlap(
            conn, leave["employee_id"], leave["start_date"], leave["end_date"], leave_id
        )
        if conflict:
            raise AppError(
                409,
                "OVERLAP",
                "Leave overlaps with an already approved leave",
                {
                    "conflicting_leave_id": conflict["id"],
                    "conflicting_start_date": conflict["start_date"],
                    "conflicting_end_date": conflict["end_date"],
                },
            )
        return db.mark_approved(conn, leave_id)
