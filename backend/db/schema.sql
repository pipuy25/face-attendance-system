-- Schema PostgreSQL cho hệ thống chấm công. Đây là nguồn duy nhất định nghĩa bảng;
-- app/models.py chỉ ánh xạ lại các bảng này sang Python.

CREATE TABLE employees (
    id               SERIAL PRIMARY KEY,
    code             VARCHAR(20)  NOT NULL UNIQUE,      -- mã nhân viên, vd NV001
    full_name        VARCHAR(120) NOT NULL,
    department       VARCHAR(80),
    is_active        BOOLEAN      NOT NULL DEFAULT TRUE, -- nghỉ việc thì đặt FALSE, không xóa dòng
    face_enrolled_at TIMESTAMPTZ,                        -- NULL = chưa đăng ký khuôn mặt
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Mỗi LẦN nhận diện là một dòng, kể cả lần thất bại.
CREATE TABLE recognition_logs (
    id                 BIGSERIAL PRIMARY KEY,
    created_at         TIMESTAMPTZ NOT NULL,
    action             VARCHAR(3)  NOT NULL CHECK (action IN ('in', 'out')),
    outcome            VARCHAR(20) NOT NULL
                       CHECK (outcome IN ('matched', 'unknown', 'no_face', 'multiple_faces')),
    employee_id        INTEGER REFERENCES employees (id), -- người hệ thống ĐOÁN
    score              DOUBLE PRECISION,                  -- điểm tương đồng, không phải xác suất đúng
    threshold          DOUBLE PRECISION NOT NULL,         -- ngưỡng đang dùng lúc đó
    latency_ms         DOUBLE PRECISION NOT NULL,
    reason             VARCHAR(30) NOT NULL,              -- kết quả nghiệp vụ, vd already_checked_in
    -- Phần admin đối chiếu
    review_status      VARCHAR(10) NOT NULL DEFAULT 'pending'
                       CHECK (review_status IN ('pending', 'correct', 'wrong')),
    actual_employee_id INTEGER REFERENCES employees (id), -- người THẬT, khi hệ thống sai
    review_note        VARCHAR(255),
    reviewed_at        TIMESTAMPTZ
);
CREATE INDEX ix_logs_created_at ON recognition_logs (created_at);
CREATE INDEX ix_logs_review_status ON recognition_logs (review_status);

-- Bản ghi chấm công CHÍNH THỨC. Sửa sai = hủy dòng cũ (voided_at) + thêm dòng mới, không xóa.
CREATE TABLE attendance_events (
    id          BIGSERIAL PRIMARY KEY,
    employee_id INTEGER     NOT NULL REFERENCES employees (id),
    action      VARCHAR(3)  NOT NULL CHECK (action IN ('in', 'out')),
    work_date   DATE        NOT NULL,                     -- ngày theo giờ Việt Nam
    occurred_at TIMESTAMPTZ NOT NULL,
    log_id      BIGINT      NOT NULL REFERENCES recognition_logs (id),
    voided_at   TIMESTAMPTZ
);
CREATE INDEX ix_events_work_date ON attendance_events (work_date);

-- Chống trùng ở tầng CSDL: mỗi người, mỗi ngày chỉ có 1 lần vào và 1 lần ra còn hiệu lực.
CREATE UNIQUE INDEX uq_event_active
    ON attendance_events (employee_id, work_date, action)
    WHERE voided_at IS NULL;

-- Mẫu khuôn mặt (pgvector). Chỉ lưu vector 512 chiều, không lưu ảnh.
-- Không tạo index vector: vài trăm người thì quét hết vẫn nhanh và luôn chính xác.
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE face_embeddings (
    id            SERIAL PRIMARY KEY,
    employee_id   INTEGER     NOT NULL REFERENCES employees (id) ON DELETE CASCADE,
    embedding     vector(512) NOT NULL,
    model_version TEXT        NOT NULL,                  -- không so vector khác mô hình
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (employee_id, model_version)                  -- đăng ký lại thì thay mẫu cũ
);
