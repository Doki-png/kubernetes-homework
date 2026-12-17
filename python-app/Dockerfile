# One image for both the Python backend and the load generator
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_MODE=server

WORKDIR /app

# dependencies first, so this layer is cached when only app.py changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .

# do not run as root
RUN useradd --create-home --uid 10001 appuser
USER 10001

EXPOSE 5000

CMD ["python", "app.py"]
