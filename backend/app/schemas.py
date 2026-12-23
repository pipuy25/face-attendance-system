"""Định dạng dữ liệu vào/ra của API. Đây chính là API contract với Frontend."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Action = Literal["in", "out"]
Outcome = Literal["matched", "unknown", "no_face", "multiple_faces"]
ReviewStatus = Literal["pending", "correct", "wrong"]
Reason = Literal[
    "ok",
    "no_face",
    "multiple_faces",
    "unknown",
    "employee_inactive",
    "already_checked_in",
    "not_checked_in",
    "already_checked_out",
]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class EmployeeCreate(BaseModel):
    code: str = Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9_-]+$")
    full_name: str = Field(min_length=1, max_length=120)
    department: str | None = Field(default=None, max_length=80)


class EmployeeUpdate(BaseModel):
    full_name: str = Field(default="", min_length=1, max_length=120)
    department: str | None = Field(default=None, max_length=80)
    is_active: bool = True


class EmployeeOut(ORMModel):
    id: int
    code: str
    full_name: str
    department: str | None
    is_active: bool
    face_enrolled_at: datetime | None


class CheckResult(BaseModel):
    accepted: bool  # True = đã ghi chấm công
    reason: Reason  # mã máy đọc, Frontend dựa vào đây
    message: str  # câu tiếng Việt để hiển thị
    log_id: int
    action: Action
    occurred_at: datetime
    employee_code: str | None = None
    employee_name: str | None = None
    score: float | None = None


class AttendanceDay(BaseModel):
    employee_id: int
    employee_code: str
    employee_name: str
    work_date: date
    check_in_at: datetime | None
    check_out_at: datetime | None


class LogOut(ORMModel):
    id: int
    created_at: datetime
    action: Action
    outcome: Outcome
    employee_id: int | None
    score: float | None
    threshold: float
    latency_ms: float
    reason: Reason
    review_status: ReviewStatus
    actual_employee_id: int | None
    review_note: str | None
    reviewed_at: datetime | None


class ReviewIn(BaseModel):
    verdict: Literal["correct", "wrong"]
    actual_employee_id: int | None = None
    note: str | None = Field(default=None, max_length=255)


class ReviewOut(BaseModel):
    log: LogOut
    voided_event_id: int | None  # bản chấm công bị hủy, nếu có
    new_event_id: int | None  # bản chấm công ghi lại cho đúng người, nếu có


class RecognitionStats(BaseModel):
    window_days: int
    total: int
    pending_review: int
    reviewed_matches: int  # mẫu số
    wrong_matches: int  # tử số
    false_rejects: int  # nhân viên thật nhưng hệ thống không nhận ra
    wrong_match_ratio: float | None  # None khi chưa có lượt nào được đối chiếu
