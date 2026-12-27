# Chọn kho vector cho chấm công

**Giữ pgvector trên PostgreSQL** cho quy mô bài tập. Backend đang lưu nhân viên, mẫu khuôn mặt và sự kiện trong cùng CSDL. [Truy vấn hiện tại](../backend/app/recognizer.py) lọc theo phiên bản mô hình, nối trực tiếp với bảng nhân viên và trả về điểm cosine. Với Qdrant, nhóm cần vận hành thêm dịch vụ và đồng bộ mã nhân viên khi cập nhật hoặc xóa hồ sơ.

## Nhận diện trên ảnh thật

InsightFace buffalo_sc tạo vector float32 chuẩn hóa L2, 512 chiều. Trên London Set, 47 người dùng để hiệu chỉnh, 48 người khác để kiểm tra. Đăng ký 24 người bằng ba góc chụp trung tính rồi dùng ảnh cười chính diện của cả 48 người để thử. Với ngưỡng ≥ 0,60, mô hình nhận đúng 24/24 nhân viên và từ chối đúng 24/24 khách khi so khớp trong RAM. Cần đo lại khi đổi camera hoặc điều kiện ánh sáng. Xem [kết quả 1:N](../ml/calibration.json) và [quy trình](../ml/README.md).

## Tra cứu vector trên hai dịch vụ

[Chương trình đo](../ml/compare_vectors.py) sinh vector chuẩn hóa 512 chiều với seed 49616. Mỗi quy mô có 100 truy vấn tạo từ mẫu với cosine mục tiêu 0,59, 0,61, 0,75 hoặc 0,90 và 100 truy vấn độc lập. Cả hai hệ tìm chính xác một ứng viên theo cosine trên cùng dữ liệu. Mỗi hệ chạy 20 lượt làm nóng, sau đó đo 200 lượt tuần tự và đảo thứ tự hai hệ sau từng truy vấn.

| Hồ sơ | Hệ | Trung vị (ms) | p95 (ms) | Khớp NumPy cả ID và quyết định ≥ 0,60 |
|---:|---|---:|---:|---:|
| 100 | pgvector | 0,7615 | 0,9492 | 200/200 |
| 100 | Qdrant | 1,3701 | 1,7907 | 200/200 |
| 1.000 | pgvector | 2,8698 | 3,0708 | 200/200 |
| 1.000 | Qdrant | 1,6009 | 2,0224 | 200/200 |

Sai lệch điểm lớn nhất so với NumPy dưới 0,0000005. pgvector có độ trễ thấp hơn ở 100 hồ sơ. Tại 1.000 hồ sơ, Qdrant có p95 thấp hơn khoảng 1,05 ms. Nhóm có thể cân nhắc lại khi đo trên tải đồng thời thực tế nếu độ trễ tìm kiếm ảnh hưởng đến trải nghiệm chấm công.

Một lần chạy trên GitHub Actions với PostgreSQL 16.16, pgvector 1.0.0 và Qdrant 1.15.5. Thời gian tính từ phía Python, gồm chuyển đổi dữ liệu và giao tiếp nội bộ qua psycopg hoặc HTTP, loại trừ suy luận ảnh, ghi dữ liệu và các bước nghiệp vụ. Phép đo dùng bảng tạm và collection riêng, cùng một phiên bản vector, không có chỉ mục gần đúng. Tỷ lệ khớp NumPy chỉ đo tính nhất quán của phép tìm kiếm. [Nhật ký lần đo](https://github.com/pipuy25/face-attendance-system/actions/runs/52099054381)

Sau khi merge, vào GitHub Actions, chọn **Vector comparison** rồi **Run workflow**. Xem bốn dòng JSON ở bước chạy `python -m ml.compare_vectors`. [Cấu hình môi trường](../.github/workflows/vector-comparison.yml)
