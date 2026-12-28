FROM python:3.12-slim
WORKDIR /app
RUN pip install --no-cache-dir uv
COPY core /app/core
COPY backend /app/backend
RUN pip install --no-cache-dir /app/core /app/backend
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--app-dir", "/app/backend", "--host", "0.0.0.0", "--port", "8000"]