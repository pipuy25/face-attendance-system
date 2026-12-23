# Wireframe giao diện

Phác bố cục trước khi dựng `frontend/`. Luồng và quyền theo [overview.md](overview.md).

| Người dùng | Màn hình |
|---|---|
| Nhân viên | Chấm công |
| Quản trị viên | Nhân viên, Đăng ký khuôn mặt, Lịch sử, Đối chiếu, Giám sát |

## 1. Chấm công
![Chấm công](wireframes/cham-cong.svg)

Camera chiếm phần lớn màn hình. Nhân viên chỉ cần bấm một nút; kết quả hiện trên thẻ chấm công.
Bị từ chối thì hiện lý do (không thấy mặt, nhiều mặt, không nhận ra, đã chấm rồi...).

## 2. Nhân viên
![Nhân viên](wireframes/nhan-vien.svg)

## 3. Đăng ký khuôn mặt
![Đăng ký khuôn mặt](wireframes/dang-ky-khuon-mat.svg)

Mở từ nút "Đăng ký mặt" ở màn hình Nhân viên. Nút lưu chỉ bật khi đủ 3 ảnh.

## 4. Lịch sử
![Lịch sử](wireframes/lich-su.svg)

## 5. Đối chiếu
![Đối chiếu](wireframes/doi-chieu.svg)

Đánh dấu sai sẽ hủy lượt chấm công cũ và ghi lại cho đúng người nếu chọn người thật.

## 6. Giám sát
![Giám sát](wireframes/giam-sat.svg)

Chỉ hiện số tổng từ API. Biểu đồ theo thời gian và cảnh báo nằm ở Grafana.
