# Build từ thư mục gốc của repo: docker build -f backend/Dockerfile .
FROM python:3.11-slim
WORKDIR /app

# Thư viện hệ thống mà OpenCV cần
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
COPY ml/requirements.txt ./ml-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r ml-requirements.txt

# Tải trọng số lúc build (có kiểm tra SHA-256), nên lúc chạy không cần mạng.
# Đặt trước phần chép code để sửa code không phải tải lại.
COPY ml/__init__.py ml/face.py ./ml/
RUN python -c "from ml.face import weights; weights()"

COPY ml/ ./ml/
COPY backend/ ./

# Từ chối ảnh giải nén ra quá lớn (file nhỏ vẫn có thể bung ra hàng GB)
ENV OPENCV_IO_MAX_IMAGE_PIXELS=50000000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
