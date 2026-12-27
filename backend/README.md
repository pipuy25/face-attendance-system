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
| `app/recognizer.py` | Gọi mô hình của `ml/`, lưu và tìm vector bằng pgvector; có bản giả để test |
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

## Nhận diện khuôn mặt

`RECOGNIZER` trong `.env` chọn bộ nhận diện:

| Giá trị | Tác dụng |
|---|---|
| `insightface` | Mô hình thật của `ml/face.py`, vector 512 chiều lưu trong PostgreSQL bằng pgvector |
| `fake` | Bản giả, coi mọi ảnh là `FAKE_DEFAULT_CODE`. Chỉ để phát triển, không dùng khi demo |

`GET /ready` cho biết phiên bản đang chạy, vd `buffalo_sc-v0.7-320-l2-v1`.

- **Đăng ký:** 3-5 ảnh khác nhau, ML gộp thành một vector, Backend lưu vào `face_embeddings` kèm phiên bản mô hình. Đăng ký lại thì thay mẫu cũ.
- **Chấm công:** ML trích vector, pgvector tìm người gần nhất, điểm = 1 - khoảng cách cosine. `service.py` so điểm với `FACE_THRESHOLD` (mặc định 0,60). Xem [hướng dẫn hiệu chỉnh và cache trọng số](../ml/README.md).
- **Vì sao pgvector:** dùng chung PostgreSQL nên không thêm dịch vụ, và lưu mẫu cùng thông tin nhân viên trong một giao dịch.
- Đổi mô hình thì mọi người phải đăng ký lại, vì vector của hai mô hình không so được với nhau.
- Trọng số được tải lúc build Docker và kiểm tra SHA-256, không nằm trong Git. InsightFace chỉ cho dùng trọng số vào nghiên cứu phi thương mại.

Test với mô hình thật (cần mạng, tải khoảng 136 MB), chạy trong `backend`:

```bash
pip install -r ../ml/requirements.txt
# PowerShell: $env:RUN_FACE_MODEL="1"
RUN_FACE_MODEL=1 python -m pytest -k real_model
```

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
