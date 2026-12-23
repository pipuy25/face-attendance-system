# Backend chấm công bằng khuôn mặt

## Chạy bằng Docker (đứng ở thư mục gốc của repo)

```bash
copy .env.example .env        # Linux/macOS: cp .env.example .env
docker compose up --build
```

Mở http://localhost:8000/docs. Các API quản trị cần header `X-Admin-Key` bằng `ADMIN_API_KEY` trong `.env`.

Sửa `backend/db/schema.sql` sau lần chạy đầu thì phải tạo lại CSDL: `docker compose down -v` (xóa hết dữ liệu) rồi `up` lại.

## Chạy test

```bash
docker compose up -d db
docker compose exec db createdb -U chamcong chamcong_test   # chỉ lần đầu
cd backend
python -m venv .venv
.venv\Scripts\activate        # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m pytest
ruff check .
```

Test xóa sạch CSDL nó dùng, nên chỉ chấp nhận CSDL có tên kết thúc bằng `_test`. Nếu đổi tài khoản CSDL trong `.env`, đặt biến `TEST_DATABASE_URL` tương ứng.

## Cấu trúc

| File | Vai trò |
|---|---|
| `db/schema.sql` | Định nghĩa bảng, ràng buộc, index |
| `app/main.py` | Endpoint: nhận request, kiểm tra quyền, trả phản hồi |
| `app/schemas.py` | API contract: kiểu dữ liệu vào/ra |
| `app/service.py` | Nghiệp vụ: quy tắc vào/ra, ghi log, đối chiếu, thống kê |
| `app/recognizer.py` | Điểm nối với ML, có bản giả để phát triển |
| `app/models.py`, `app/db.py` | Ánh xạ bảng, kết nối CSDL |
| `app/metrics.py` | Số liệu Prometheus |
| `openapi.json` | Contract xuất sẵn cho Frontend |

## Endpoint

| Phương thức và đường dẫn | Quyền | Tác dụng |
|---|---|---|
| `POST /api/v1/attendance/check` | Mở | Form `image` + `action` (`in`/`out`) |
| `GET /api/v1/attendance/history` | Admin | Lịch sử theo `date_from`, `date_to`, `employee_id` |
| `POST`, `GET /api/v1/employees` | Admin | Thêm, liệt kê nhân viên |
| `GET`, `PATCH /api/v1/employees/{id}` | Admin | Xem, sửa, cho nghỉ (`is_active=false`) |
| `POST /api/v1/employees/{id}/face` | Admin | Đăng ký khuôn mặt, form `images` gồm 3-5 ảnh |
| `GET /api/v1/recognition-logs` | Admin | Danh sách lượt nhận diện, lọc `review_status=pending` |
| `POST /api/v1/recognition-logs/{id}/review` | Admin | Xác nhận đúng/sai, sửa cho đúng người |
| `GET /api/v1/stats/recognition` | Admin | Tử số, mẫu số, tỷ lệ nhận sai |
| `GET /health`, `/ready`, `/metrics` | Mở | Vận hành |

`attendance/check` trả 200 cả khi bị từ chối; Frontend xem `accepted` và `reason`. Giá trị `reason`: `ok`, `no_face`, `multiple_faces`, `unknown`, `employee_inactive`, `already_checked_in`, `not_checked_in`, `already_checked_out`. Mã 4xx chỉ dành cho request sai (thiếu ảnh, sai định dạng).

## Nối với ML

ML viết một lớp có hai hàm như `Recognizer` trong `app/recognizer.py`:

- `enroll(employee_code, images: list[bytes]) -> FaceResult`
- `recognize(image: bytes) -> FaceResult`, gồm `status`, `employee_code` giống nhất và `score` (càng cao càng giống)

ML lưu embedding trong Qdrant/pgvector và **không tự áp ngưỡng**. Backend so `score` với `FACE_THRESHOLD`. Sau đó sửa `get_recognizer()` để trả về lớp đó và đặt `RECOGNIZER=insightface`.

Khi chưa có ML, bản giả coi mọi ảnh là nhân viên `FAKE_DEFAULT_CODE`. Không dùng bản giả khi demo nhận diện.

## Prometheus và cảnh báo

- `face_recognitions_total{outcome}`, `attendance_checks_total{action,reason}`, `face_recognition_seconds`, `face_similarity_score`
- `face_wrong_matches`, `face_reviewed_matches`, `face_wrong_match_ratio`, `face_false_rejects`

Gợi ý điều kiện cảnh báo cho Grafana (5% và 20 lượt chỉ là số minh họa):

```
face_wrong_match_ratio > 0.05 and face_reviewed_matches >= 20
```

## Giới hạn hiện tại

- Mỗi người một lần vào, một lần ra mỗi ngày; chưa hỗ trợ ca đêm qua 0 giờ.
- Quyền admin là một khóa chung, chưa có tài khoản riêng, nên chưa biết admin nào đã sửa.
- `attendance/check` và `/metrics` đang mở: chỉ dùng trong mạng nội bộ.
- Không lưu ảnh, nên admin cần cách khác để biết người thật (hỏi trực tiếp, sổ trực).
- Chưa chống giả mạo bằng ảnh in hoặc điện thoại.
