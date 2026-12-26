"""Khởi tạo ứng dụng và khai báo endpoint. Xem tài liệu tự sinh tại /docs."""

import secrets
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app import metrics, service
from app.config import settings
from app.db import get_db
from app.models import AttendanceEvent, Employee, RecognitionLog
from app.recognizer import BadImage, Recognizer, get_recognizer
from app.schemas import (
    Action,
    AttendanceDay,
    CheckResult,
    EmployeeCreate,
    EmployeeOut,
    EmployeeUpdate,
    LogOut,
    Outcome,
    RecognitionStats,
    ReviewIn,
    ReviewOut,
    ReviewStatus,
)


def require_admin(x_admin_key: Annotated[str, Header()] = "") -> None:
    expected = settings.admin_api_key
    if not expected or not secrets.compare_digest(
        x_admin_key.encode(), expected.encode()
    ):
        raise HTTPException(401, "Thiếu hoặc sai X-Admin-Key")


def read_image(image: Annotated[UploadFile, File()]) -> bytes:
    """Kiểm tra loại file, dung lượng rồi trả về nội dung ảnh."""
    if not (image.content_type or "").startswith("image/"):
        raise HTTPException(415, "File gửi lên phải là ảnh")
    limit = settings.max_image_mb * 1024 * 1024
    data = image.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"Ảnh vượt quá {settings.max_image_mb} MB")
    if not data:
        raise HTTPException(422, "Ảnh rỗng")
    return data


def read_images(images: Annotated[list[UploadFile], File()]) -> list[bytes]:
    if not 3 <= len(images) <= 5:
        raise HTTPException(422, "Cần từ 3 đến 5 ảnh khuôn mặt")
    return [read_image(image) for image in images]


DB = Annotated[Session, Depends(get_db)]
Face = Annotated[Recognizer, Depends(get_recognizer)]
Now = Annotated[datetime, Depends(service.now_utc)]
Image = Annotated[bytes, Depends(read_image)]
Images = Annotated[list[bytes], Depends(read_images)]


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Nạp mô hình ngay khi khởi động: có lỗi thì biết liền, lượt đầu không bị chậm."""
    get_recognizer()
    yield


app = FastAPI(title="API chấm công bằng khuôn mặt", version="0.2.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(BadImage)
def bad_image(_: Request, exc: BadImage) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=422)


public = APIRouter(prefix="/api/v1")
admin = APIRouter(prefix="/api/v1", dependencies=[Depends(require_admin)])


def find_employee(db: Session, employee_id: int) -> Employee:
    employee = db.get(Employee, employee_id)
    if employee is None:
        raise HTTPException(404, "Không tìm thấy nhân viên")
    return employee


# ---------- Vận hành ----------
@app.get("/health", tags=["vận hành"])
def health() -> dict[str, str]:
    """Ứng dụng có đang chạy không (không kiểm tra CSDL)."""
    return {"status": "ok"}


@app.get("/ready", tags=["vận hành"])
def ready(db: DB, recognizer: Face) -> dict[str, str]:
    """Đã nối được CSDL chưa, và đang dùng bộ nhận diện phiên bản nào."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Chưa kết nối được CSDL") from exc
    return {"status": "ready", "recognizer": recognizer.version}


@app.get("/metrics", tags=["vận hành"])
def prometheus_metrics(db: DB, now: Now) -> Response:
    stats = service.recognition_stats(db, now)
    metrics.REVIEWED.set(stats.reviewed_matches)
    metrics.WRONG.set(stats.wrong_matches)
    metrics.FALSE_REJECTS.set(stats.false_rejects)
    ratio = stats.wrong_match_ratio
    metrics.WRONG_RATIO.set(float("nan") if ratio is None else ratio)
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# ---------- Chấm công (màn hình camera) ----------
@public.post("/attendance/check", tags=["chấm công"])
def check(
    db: DB, recognizer: Face, now: Now, image: Image, action: Annotated[Action, Form()]
) -> CheckResult:
    """Gửi ảnh và action = in | out. Bị từ chối vẫn trả 200 với accepted = false."""
    return service.check_attendance(db, recognizer, image, action, now)


# ---------- Quản trị ----------
@admin.post("/employees", status_code=201, tags=["nhân viên"])
def create_employee(db: DB, body: EmployeeCreate) -> EmployeeOut:
    employee = Employee(**body.model_dump(), is_active=True)
    db.add(employee)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Mã nhân viên đã tồn tại") from exc
    return EmployeeOut.model_validate(employee)


@admin.get("/employees", tags=["nhân viên"])
def list_employees(db: DB, active_only: bool = False) -> list[EmployeeOut]:
    query = select(Employee).order_by(Employee.code)
    if active_only:
        query = query.where(Employee.is_active)
    return [EmployeeOut.model_validate(e) for e in db.scalars(query)]


@admin.get("/employees/{employee_id}", tags=["nhân viên"])
def get_employee(db: DB, employee_id: int) -> EmployeeOut:
    return EmployeeOut.model_validate(find_employee(db, employee_id))


@admin.patch("/employees/{employee_id}", tags=["nhân viên"])
def update_employee(db: DB, employee_id: int, body: EmployeeUpdate) -> EmployeeOut:
    """Chỉ sửa trường được gửi lên. Nghỉ việc: is_active = false."""
    employee = find_employee(db, employee_id)
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(employee, field, value)
    db.commit()
    return EmployeeOut.model_validate(employee)


@admin.post("/employees/{employee_id}/face", tags=["nhân viên"])
def enroll_face(
    db: DB, recognizer: Face, now: Now, employee_id: int, images: Images
) -> EmployeeOut:
    """Đăng ký bằng 3-5 ảnh khác nhau. Chỉ lưu vector, không lưu ảnh gốc."""
    employee = find_employee(db, employee_id)
    result = recognizer.enroll(db, employee, images)
    if result.status != "ok":
        message = service.ENROLL_MESSAGES.get(result.status, "Ảnh không dùng được")
        raise HTTPException(422, message)
    employee.face_enrolled_at = now
    db.commit()
    return EmployeeOut.model_validate(employee)


@admin.get("/attendance/history", tags=["chấm công"])
def history(
    db: DB,
    date_from: date,
    date_to: date,
    employee_id: int | None = None,
) -> list[AttendanceDay]:
    """Gộp vào/ra thành một dòng cho mỗi người mỗi ngày."""
    query = (
        select(AttendanceEvent, Employee)
        .join(Employee, Employee.id == AttendanceEvent.employee_id)
        .where(
            AttendanceEvent.voided_at.is_(None),
            AttendanceEvent.work_date.between(date_from, date_to),
        )
        .order_by(AttendanceEvent.work_date.desc(), Employee.code)
    )
    if employee_id is not None:
        query = query.where(Employee.id == employee_id)
    days: dict[tuple[int, date], AttendanceDay] = {}
    for event, employee in db.execute(query):
        day = days.setdefault(
            (employee.id, event.work_date),
            AttendanceDay(
                employee_id=employee.id,
                employee_code=employee.code,
                employee_name=employee.full_name,
                work_date=event.work_date,
                check_in_at=None,
                check_out_at=None,
            ),
        )
        if event.action == "in":
            day.check_in_at = event.occurred_at
        else:
            day.check_out_at = event.occurred_at
    return list(days.values())


@admin.get("/recognition-logs", tags=["đối chiếu"])
def list_logs(
    db: DB,
    review_status: ReviewStatus | None = None,
    outcome: Outcome | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[LogOut]:
    query = select(RecognitionLog).order_by(RecognitionLog.id.desc())
    if review_status:
        query = query.where(RecognitionLog.review_status == review_status)
    if outcome:
        query = query.where(RecognitionLog.outcome == outcome)
    return [
        LogOut.model_validate(row)
        for row in db.scalars(query.limit(limit).offset(offset))
    ]


@admin.post("/recognition-logs/{log_id}/review", tags=["đối chiếu"])
def review(db: DB, now: Now, log_id: int, body: ReviewIn) -> ReviewOut:
    """Admin xác nhận đúng/sai. Nếu sai: hủy chấm công cũ, ghi lại cho đúng người."""
    try:
        log, voided_id, new_id = service.review_log(db, log_id, body, now)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except service.ReviewError as exc:
        raise HTTPException(409, str(exc)) from exc
    return ReviewOut(
        log=LogOut.model_validate(log), voided_event_id=voided_id, new_event_id=new_id
    )


@admin.get("/stats/recognition", tags=["đối chiếu"])
def stats(db: DB, now: Now) -> RecognitionStats:
    return service.recognition_stats(db, now)


app.include_router(public)
app.include_router(admin)
