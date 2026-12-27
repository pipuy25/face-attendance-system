"""Nghiệp vụ chấm công. Không có HTTP trong file này."""

import time
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import case, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import metrics
from app.config import settings
from app.models import AttendanceEvent, Employee, RecognitionLog
from app.recognizer import Recognizer
from app.schemas import CheckResult, RecognitionStats, ReviewIn

MESSAGES = {
    "ok": "Chấm công thành công",
    "no_face": "Không thấy khuôn mặt, hãy đứng gần camera hơn",
    "multiple_faces": "Có nhiều khuôn mặt, hãy đứng từng người một",
    "unknown": "Không nhận ra, hãy thử lại hoặc liên hệ quản trị",
    "employee_inactive": "Nhân viên không còn hoạt động",
    "already_checked_in": "Hôm nay bạn đã chấm công vào rồi",
    "not_checked_in": "Hôm nay bạn chưa chấm công vào",
    "already_checked_out": "Hôm nay bạn đã chấm công ra rồi",
}


# Lỗi của bộ ảnh đăng ký; mã lỗi do ml.face trả về
ENROLL_MESSAGES = {
    "no_face": "Có ảnh không thấy khuôn mặt",
    "multiple_faces": "Có ảnh chứa nhiều khuôn mặt",
    "small_face": "Khuôn mặt quá nhỏ, hãy chụp gần hơn",
    "duplicate": "Có ảnh bị trùng, hãy chụp các ảnh khác nhau",
    "inconsistent": "Các ảnh không giống cùng một người, hãy chụp lại",
}


class ReviewError(Exception):
    """Yêu cầu đối chiếu không hợp lệ."""


def now_utc() -> datetime:
    return datetime.now(UTC)


def to_work_date(moment: datetime) -> date:
    """Lưu giờ UTC, nhưng "ngày công" phải tính theo giờ Việt Nam."""
    return moment.astimezone(ZoneInfo(settings.timezone)).date()


def active_event(
    db: Session, employee_id: int, work_date: date, action: str
) -> AttendanceEvent | None:
    return db.scalar(
        select(AttendanceEvent).where(
            AttendanceEvent.employee_id == employee_id,
            AttendanceEvent.work_date == work_date,
            AttendanceEvent.action == action,
            AttendanceEvent.voided_at.is_(None),
        )
    )


def attendance_rule(
    db: Session, employee: Employee, action: str, work_date: date
) -> str:
    """Trả về "ok" nếu được phép ghi, ngược lại là lý do từ chối."""
    if not employee.is_active:
        return "employee_inactive"
    has_in = active_event(db, employee.id, work_date, "in") is not None
    has_out = active_event(db, employee.id, work_date, "out") is not None
    if action == "in":
        return "already_checked_in" if has_in else "ok"
    if not has_in:
        return "not_checked_in"
    return "already_checked_out" if has_out else "ok"


def insert_event(db: Session, employee_id: int, log: RecognitionLog) -> int | None:
    """Ghi chấm công. None nếu request khác vừa ghi trước (unique index chặn)."""
    event = AttendanceEvent(
        employee_id=employee_id,
        action=log.action,
        work_date=to_work_date(log.created_at),
        occurred_at=log.created_at,
        log_id=log.id,
    )
    try:
        with db.begin_nested():  # savepoint: lỗi ở đây không làm mất dòng log
            db.add(event)
    except IntegrityError:
        return None
    return event.id


def check_attendance(
    db: Session, recognizer: Recognizer, image: bytes, action: str, now: datetime
) -> CheckResult:
    # 1. Gọi ML và đo thời gian
    started = time.perf_counter()
    face = recognizer.recognize(db, image)
    latency = time.perf_counter() - started

    # 2. So điểm với ngưỡng để ra kết quả nhận diện
    employee = None
    if face.status != "ok":
        outcome = face.status
    else:
        if face.score is not None and face.score >= settings.face_threshold:
            employee = db.scalar(
                select(Employee).where(Employee.code == face.employee_code)
            )
        outcome = "matched" if employee else "unknown"

    # 3. Áp quy tắc chấm công
    if employee:
        reason = attendance_rule(db, employee, action, to_work_date(now))
    else:
        reason = outcome

    # 4. Luôn ghi log, kể cả khi thất bại
    log = RecognitionLog(
        created_at=now,
        action=action,
        outcome=outcome,
        employee_id=employee.id if employee else None,
        score=face.score,
        threshold=settings.face_threshold,
        latency_ms=latency * 1000,
        reason=reason,
        review_status="pending",
    )
    db.add(log)
    db.flush()  # lấy log.id

    # 5. Hợp lệ thì ghi chấm công
    if reason == "ok" and insert_event(db, employee.id, log) is None:
        reason = "already_checked_in" if action == "in" else "already_checked_out"
        log.reason = reason
    db.commit()

    metrics.RECOGNITIONS.labels(outcome=outcome).inc()
    metrics.CHECKS.labels(action=action, reason=reason).inc()
    metrics.LATENCY.observe(latency)
    if face.score is not None:
        metrics.SCORE.observe(face.score)
    return CheckResult(
        accepted=reason == "ok",
        reason=reason,
        message=MESSAGES[reason],
        log_id=log.id,
        action=action,
        occurred_at=now,
        employee_code=employee.code if employee else None,
        employee_name=employee.full_name if employee else None,
        score=face.score,
    )


def review_log(
    db: Session, log_id: int, data: ReviewIn, now: datetime
) -> tuple[RecognitionLog, int | None, int | None]:
    """Admin đối chiếu một lượt. Trả về (log, id bị hủy, id ghi mới)."""
    # Khóa dòng để hai admin không xử lý cùng lúc
    log = db.get(RecognitionLog, log_id, with_for_update=True)
    if log is None:
        raise LookupError("Không tìm thấy lượt nhận diện")
    if log.review_status != "pending":
        raise ReviewError("Lượt này đã được đối chiếu")

    actual = None
    if data.actual_employee_id is not None:
        if data.verdict == "correct":
            raise ReviewError("Chỉ nhập actual_employee_id khi kết quả sai")
        if data.actual_employee_id == log.employee_id:
            raise ReviewError("Người thật trùng với người hệ thống đã nhận")
        actual = db.get(Employee, data.actual_employee_id)
        if actual is None:
            raise ReviewError("actual_employee_id không tồn tại")
    elif data.verdict == "wrong" and log.outcome != "matched":
        raise ReviewError("Hệ thống không nhận ra ai: cần actual_employee_id")

    log.review_status = data.verdict
    log.actual_employee_id = actual.id if actual else None
    log.review_note = data.note
    log.reviewed_at = now

    voided_id = new_id = None
    if data.verdict == "wrong":
        event = db.scalar(
            select(AttendanceEvent).where(
                AttendanceEvent.log_id == log.id, AttendanceEvent.voided_at.is_(None)
            )
        )
        if event:
            event.voided_at = now
            voided_id = event.id
            db.flush()
        if actual:
            rule = attendance_rule(db, actual, log.action, to_work_date(log.created_at))
            if rule == "ok":
                new_id = insert_event(db, actual.id, log)
    db.commit()
    return log, voided_id, new_id


def recognition_stats(db: Session, now: datetime) -> RecognitionStats:
    """Tỷ lệ nhận sai CHỈ tính trên lượt matched đã được admin đối chiếu."""
    matched = RecognitionLog.outcome == "matched"
    pending = RecognitionLog.review_status == "pending"
    wrong = RecognitionLog.review_status == "wrong"

    def count(condition):
        return func.count(case((condition, 1)))

    since = now - timedelta(days=settings.stats_window_days)
    total, n_pending, reviewed, n_wrong, n_rejects = db.execute(
        select(
            func.count(),
            count(pending),
            count(matched & ~pending),
            count(matched & wrong),
            count((RecognitionLog.outcome == "unknown") & wrong),
        ).where(RecognitionLog.created_at >= since)
    ).one()
    return RecognitionStats(
        window_days=settings.stats_window_days,
        total=total,
        pending_review=n_pending,
        reviewed_matches=reviewed,
        wrong_matches=n_wrong,
        false_rejects=n_rejects,
        wrong_match_ratio=n_wrong / reviewed if reviewed else None,
    )
