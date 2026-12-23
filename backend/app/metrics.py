"""Số liệu cho Prometheus. Nhãn không được chứa mã nhân viên (riêng tư)."""

from prometheus_client import Counter, Gauge, Histogram

RECOGNITIONS = Counter(
    "face_recognitions", "Số lượt nhận diện theo kết quả", ["outcome"]
)
CHECKS = Counter(
    "attendance_checks", "Số lượt chấm công theo lý do", ["action", "reason"]
)
LATENCY = Histogram(
    "face_recognition_seconds",
    "Thời gian nhận diện (giây)",
    buckets=(0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, 5),
)
SCORE = Histogram(
    "face_similarity_score",
    "Điểm tương đồng của ứng viên giống nhất",
    buckets=(0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
)
# Các số dưới tính lại từ CSDL mỗi lần Prometheus đọc /metrics
REVIEWED = Gauge("face_reviewed_matches", "Số lượt matched đã đối chiếu (mẫu số)")
WRONG = Gauge("face_wrong_matches", "Số lượt nhận nhầm người (tử số)")
FALSE_REJECTS = Gauge(
    "face_false_rejects", "Số lượt từ chối nhầm nhân viên, do admin xác nhận"
)
WRONG_RATIO = Gauge(
    "face_wrong_match_ratio", "Tỷ lệ nhận sai 0-1; NaN khi chưa có lượt đối chiếu"
)
