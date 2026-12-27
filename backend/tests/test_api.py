from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from conftest import ADMIN

NV1 = "FAKE:NV001:0.92"


def get_history(client, day="2026-10-12"):
    response = client.get(
        "/api/v1/attendance/history",
        params={"date_from": day, "date_to": day},
        headers=ADMIN,
    )
    assert response.status_code == 200
    return response.json()


def get_logs(client, **params):
    return client.get("/api/v1/recognition-logs", params=params, headers=ADMIN).json()


def send_review(client, log_id, **body):
    return client.post(
        f"/api/v1/recognition-logs/{log_id}/review", json=body, headers=ADMIN
    )


# ---------- Vận hành, phân quyền, dữ liệu vào ----------
def test_health_and_ready(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/ready").status_code == 200


@pytest.mark.parametrize("path", ["employees", "recognition-logs", "stats/recognition"])
def test_admin_api_needs_key(client, path):
    assert client.get(f"/api/v1/{path}").status_code == 401
    wrong = {"X-Admin-Key": "sai"}
    assert client.get(f"/api/v1/{path}", headers=wrong).status_code == 401


def test_duplicate_code_rejected(client, add_employee):
    add_employee("NV001")
    body = {"code": "NV001", "full_name": "Trùng"}
    response = client.post("/api/v1/employees", json=body, headers=ADMIN)
    assert response.status_code == 409


def test_update_only_sent_fields(client, add_employee):
    employee_id = add_employee("NV001")
    url = f"/api/v1/employees/{employee_id}"
    updated = client.patch(url, json={"department": "Kho"}, headers=ADMIN).json()
    assert updated["department"] == "Kho"
    assert updated["full_name"] == "Nhân viên NV001"
    assert updated["is_active"] is True
    assert client.patch(url, json={"full_name": ""}, headers=ADMIN).status_code == 422


def test_enroll_face(client, add_employee):
    url = f"/api/v1/employees/{add_employee('NV001')}/face"
    good = [("images", ("a.jpg", b"anh", "image/jpeg"))] * 3
    bad = [*good, ("images", ("b.jpg", b"FAKE:no_face", "image/jpeg"))]
    assert client.post(url, files=good[:2], headers=ADMIN).status_code == 422
    assert client.post(url, files=bad, headers=ADMIN).status_code == 422
    response = client.post(url, files=good, headers=ADMIN)
    assert response.json()["face_enrolled_at"] is not None


def test_check_rejects_bad_input(client):
    url = "/api/v1/attendance/check"
    image = {"image": ("a.jpg", b"x", "image/jpeg")}
    text_file = {"image": ("a.txt", b"x", "text/plain")}
    assert client.post(url, data={"action": "nghi"}, files=image).status_code == 422
    assert client.post(url, data={"action": "in"}, files=text_file).status_code == 415


# ---------- Logic vào/ra ----------
def test_full_day(client, clock, add_employee, check):
    add_employee("NV001")
    assert check("in", NV1)["accepted"] is True
    clock.now += timedelta(hours=9)
    assert check("out", NV1)["accepted"] is True
    [day] = get_history(client)
    # So thời điểm, không so chuỗi: 08:00+07:00 và 01:00Z là cùng một lúc
    check_in = datetime.fromisoformat(day["check_in_at"])
    check_out = datetime.fromisoformat(day["check_out_at"])
    assert check_in == datetime(2026, 10, 12, 1, 0, tzinfo=UTC)
    assert check_out == datetime(2026, 10, 12, 10, 0, tzinfo=UTC)


def test_order_and_duplicate_rules(add_employee, check):
    add_employee("NV001")
    assert check("out", NV1)["reason"] == "not_checked_in"
    assert check("in", NV1)["reason"] == "ok"
    assert check("in", NV1)["reason"] == "already_checked_in"
    assert check("out", NV1)["reason"] == "ok"
    assert check("out", NV1)["reason"] == "already_checked_out"


def test_inactive_employee(client, add_employee, check):
    employee_id = add_employee("NV001")
    client.patch(
        f"/api/v1/employees/{employee_id}", json={"is_active": False}, headers=ADMIN
    )
    assert check("in", NV1)["reason"] == "employee_inactive"


def test_work_date_uses_vietnam_time(client, clock, add_employee, check):
    add_employee("NV001")
    clock.now = datetime(2026, 10, 12, 17, 30, tzinfo=UTC)  # 00:30 ngày 13 ở VN
    check("in", NV1)
    assert get_history(client, "2026-10-12") == []
    assert len(get_history(client, "2026-10-13")) == 1


def test_simultaneous_requests_create_one_event(client, add_employee, check):
    add_employee("NV001")
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda _: check("in", NV1), range(8)))
    assert sum(r["accepted"] for r in results) == 1
    assert len(get_logs(client)) == 8  # lượt bị từ chối vẫn có log


# ---------- Ngưỡng và log ----------
@pytest.mark.parametrize(
    ("image", "reason"),
    [
        ("FAKE:NV001:0.5999", "unknown"),  # ngay dưới ngưỡng
        ("FAKE:NV001:0.60", "ok"),  # đúng bằng ngưỡng
        ("FAKE:NV999:0.99", "unknown"),  # ML trả mã không có trong CSDL
        ("FAKE:no_face", "no_face"),
        ("FAKE:multiple_faces", "multiple_faces"),
    ],
)
def test_every_attempt_is_logged(client, add_employee, check, image, reason):
    add_employee("NV001")
    result = check("in", image)
    assert result["reason"] == reason
    [log] = get_logs(client)
    assert (log["id"], log["reason"]) == (result["log_id"], reason)
    assert log["threshold"] == 0.60


# ---------- Admin đối chiếu ----------
def test_wrong_match_moves_attendance(client, add_employee, check):
    add_employee("NV001")
    nv2 = add_employee("NV002")
    log_id = check("in", NV1)["log_id"]
    result = send_review(client, log_id, verdict="wrong", actual_employee_id=nv2)
    assert result.status_code == 200
    assert [d["employee_code"] for d in get_history(client)] == ["NV002"]
    assert check("in", NV1)["accepted"] is True  # NV001 vẫn chấm công được
    assert send_review(client, log_id, verdict="correct").status_code == 409


def test_wrong_match_without_actual_only_voids(client, add_employee, check):
    add_employee("NV001")
    log_id = check("in", NV1)["log_id"]
    assert send_review(client, log_id, verdict="wrong").status_code == 200
    assert get_history(client) == []


def test_false_reject_can_be_fixed(client, add_employee, check):
    nv1 = add_employee("NV001")
    log_id = check("in", "FAKE:NV001:0.3")["log_id"]
    assert send_review(client, log_id, verdict="wrong").status_code == 409
    send_review(client, log_id, verdict="wrong", actual_employee_id=nv1)
    assert len(get_history(client)) == 1
    stats = client.get("/api/v1/stats/recognition", headers=ADMIN).json()
    assert (stats["false_rejects"], stats["reviewed_matches"]) == (1, 0)


def test_review_missing_log(client):
    assert send_review(client, 999, verdict="correct").status_code == 404


# ---------- Tỷ lệ nhận sai và Prometheus ----------
def test_ratio_ignores_unreviewed(client, add_employee, check):
    add_employee("NV001")
    url = "/api/v1/stats/recognition"
    assert client.get(url, headers=ADMIN).json()["wrong_match_ratio"] is None
    assert "face_wrong_match_ratio NaN" in client.get("/metrics").text

    ids = [check("in", NV1)["log_id"] for _ in range(6)]
    check("in", "FAKE:no_face")
    for log_id in ids[:3]:
        send_review(client, log_id, verdict="correct")
    send_review(client, ids[3], verdict="wrong")

    stats = client.get(url, headers=ADMIN).json()
    assert (stats["total"], stats["pending_review"]) == (7, 3)
    assert (stats["wrong_matches"], stats["reviewed_matches"]) == (1, 4)
    body = client.get("/metrics").text
    assert "face_wrong_match_ratio 0.25" in body
    assert 'face_recognitions_total{outcome="matched"}' in body
