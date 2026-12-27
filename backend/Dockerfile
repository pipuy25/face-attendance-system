# Build từ thư mục gốc của repo: docker build -f backend/Dockerfile .
# Compose tải trọng số một lần trong bước riêng, độc lập với mã ứng dụng.
FROM python:3.11-slim AS face-model
COPY ml/model_cache.py /model_cache.py
ENV FACE_MODEL_CACHE=/models
RUN python /model_cache.py

# CI thay bước này bằng --build-context face-weights=ml/.cache/buffalo_sc
FROM scratch AS face-weights
COPY --from=face-model /models/buffalo_sc/ /

FROM python:3.11-slim
WORKDIR /app

# Thư viện hệ thống mà OpenCV cần
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
COPY ml/requirements.txt ./ml-requirements.txt
RUN pip install --no-cache-dir -r requirements.txt -r ml-requirements.txt

# Chỉ đưa hai tệp ONNX đã kiểm tra vào image. Không tải trọng số lúc chạy.
ENV FACE_MODEL_CACHE=/opt/face-models FACE_MODEL_OFFLINE=1
COPY --from=face-weights /det_500m.onnx /w600k_mbf.onnx /opt/face-models/buffalo_sc/
COPY ml/model_cache.py ./ml/model_cache.py
RUN python ml/model_cache.py

COPY ml/ ./ml/
COPY backend/ ./

# Từ chối ảnh giải nén ra quá lớn (file nhỏ vẫn có thể bung ra hàng GB)
ENV OPENCV_IO_MAX_IMAGE_PIXELS=50000000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
