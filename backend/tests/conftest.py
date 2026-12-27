"""Test chạy trên PostgreSQL thật vì unique index có điều kiện là một phần của logic.

CẢNH BÁO: test XÓA SẠCH CSDL được trỏ tới, nên tên CSDL bắt buộc kết thúc bằng _test.
"""

import os
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker

from app import service
from app.config import settings
from app.db import get_db
from app.main import app
from app.recognizer import FakeRecognizer, get_recognizer

TEST_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://chamcong:chamcong@localhost:5432/chamcong_test",
)
SCHEMA = Path(__file__).parents[1] / "db" / "schema.sql"
ADMIN = {"X-Admin-Key": "test-key"}


class Clock:
    """Đồng hồ giả để test quy tắc ngày công. Mặc định 08:00 giờ Việt Nam."""

    now = datetime(2026, 10, 12, 1, 0, tzinfo=UTC)


@pytest.fixture(scope="session")
def engine():
    if not (make_url(TEST_URL).database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL phải trỏ tới CSDL có tên kết thúc bằng _test")
    engine = create_engine(TEST_URL)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
        conn.connection.cursor().execute(SCHEMA.read_text(encoding="utf-8"))
    yield engine
    engine.dispose()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(engine, clock, monkeypatch):
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE attendance_events, recognition_logs, face_embeddings, "
                "employees RESTART IDENTITY CASCADE"
            )
        )
    make_session = sessionmaker(bind=engine, expire_on_commit=False)

    def test_db():
        with make_session() as session:
            yield session

    monkeypatch.setattr(settings, "admin_api_key", "test-key")
    monkeypatch.setattr(settings, "face_threshold", 0.60)
    app.dependency_overrides = {
        get_db: test_db,
        get_recognizer: FakeRecognizer,
        service.now_utc: lambda: clock.now,
    }
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides = {}


@pytest.fixture
def add_employee(client):
    def add(code):
        body = {"code": code, "full_name": f"Nhân viên {code}"}
        response = client.post("/api/v1/employees", json=body, headers=ADMIN)
        assert response.status_code == 201
        return response.json()["id"]

    return add


@pytest.fixture
def check(client):
    def send(action, content):
        response = client.post(
            "/api/v1/attendance/check",
            data={"action": action},
            files={"image": ("a.jpg", content.encode(), "image/jpeg")},
        )
        assert response.status_code == 200, response.text
        return response.json()

    return send
