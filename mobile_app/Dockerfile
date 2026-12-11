FROM mcr.microsoft.com/playwright/python:v1.50.0-noble

WORKDIR /app

COPY pyproject.toml ./
COPY app ./app

RUN pip install --no-cache-dir . \
    && python -m playwright install chromium \
    && mkdir -p /app/data/drafts /app/data/exports /app/app/static \
    && chmod -R 777 /app/data /app/app/static

ENV HOST=0.0.0.0
ENV PORT=7860
EXPOSE 7860

CMD ["sh", "-c", "uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-7860}"]
