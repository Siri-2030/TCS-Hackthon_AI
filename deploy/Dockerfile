# Build from the repo root: docker build -f deploy/Dockerfile -t app .
FROM python:3.12-slim
WORKDIR /app
COPY deploy/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Change to api.main:app once Member 3's app is merged.
ENV APP_MODULE=deploy.hello:app
CMD ["sh", "-c", "uvicorn $APP_MODULE --host 0.0.0.0 --port ${PORT:-8000}"]
