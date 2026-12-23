"""Ánh xạ bảng trong db/schema.sql sang lớp Python. Đổi bảng thì sửa cả hai nơi."""

from datetime import date, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    department: Mapped[str | None] = mapped_column(String(80))
    is_active: Mapped[bool] = mapped_column(default=True)
    face_enrolled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class RecognitionLog(Base):
    __tablename__ = "recognition_logs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    action: Mapped[str] = mapped_column(String(3))
    outcome: Mapped[str] = mapped_column(String(20))
    employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    score: Mapped[float | None]
    threshold: Mapped[float]
    latency_ms: Mapped[float]
    reason: Mapped[str] = mapped_column(String(30))
    review_status: Mapped[str] = mapped_column(String(10), default="pending")
    actual_employee_id: Mapped[int | None] = mapped_column(ForeignKey("employees.id"))
    review_note: Mapped[str | None] = mapped_column(String(255))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AttendanceEvent(Base):
    __tablename__ = "attendance_events"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"))
    action: Mapped[str] = mapped_column(String(3))
    work_date: Mapped[date]
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    log_id: Mapped[int] = mapped_column(ForeignKey("recognition_logs.id"))
    voided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
