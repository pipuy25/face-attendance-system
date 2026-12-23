# Giao diện chấm công (React + Vite)

Mặc định chạy bằng **dữ liệu mock** trong trình duyệt, không cần backend.

```bash
cd frontend
npm install
npm run dev     # http://localhost:5173
npm test        # kiểm tra quy tắc của backend giả
npm run build
```

Cần Node.js 22 trở lên.

## Gọi API thật

Sao chép `.env.example` thành `.env.local`, bỏ dấu `#` ở dòng `VITE_API_URL`, rồi chạy lại `npm run dev`.
Các màn hình quản trị sẽ hỏi **Khóa quản trị** (`ADMIN_API_KEY` của backend), chỉ giữ trong phiên trình duyệt.

## Màn hình

| Đường dẫn | Việc | API |
|---|---|---|
| `#/` | Chấm công bằng camera | `POST /attendance/check` |
| `#/nhan-vien` | Thêm, cho nghỉ, đăng ký khuôn mặt | `/employees`, `/employees/{id}/face` |
| `#/lich-su` | Lịch sử theo ngày, nhân viên | `GET /attendance/history` |
| `#/doi-chieu` | Xác nhận đúng/sai | `/recognition-logs`, `.../review` |
| `#/giam-sat` | Tỷ lệ nhận sai | `GET /stats/recognition` |

Wireframe: [docs/wireframes.md](../docs/wireframes.md).

## Cấu trúc

- `src/api/mock.js`: backend giả, cùng hình dạng dữ liệu và quy tắc vào/ra như `backend/`.
- `src/api/http.js`: gọi backend thật.
- `src/pages/`: mỗi màn hình một file.
