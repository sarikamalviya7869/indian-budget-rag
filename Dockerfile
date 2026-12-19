FROM python:3.13-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    API_HOST=0.0.0.0 \
    API_PORT=8000

COPY pyproject.toml ./
COPY src ./src
COPY data ./data
COPY chroma_db ./chroma_db

RUN pip install --no-cache-dir ".[api]"

EXPOSE 8000

CMD ["python", "-m", "src.api.app"]
