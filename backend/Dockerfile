FROM python:3.11-slim

WORKDIR /app

# Copy và cài dependencies của backend
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY ml/requirements.txt ./ml_requirements.txt
RUN pip install --no-cache-dir -r ml_requirements.txt

# Copy code backend và module ml vào container
COPY backend/ ./
COPY ml/ ./ml/

# Đảm bảo Python tìm thấy cả /app và /app/ml
ENV PYTHONPATH=/app

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]


