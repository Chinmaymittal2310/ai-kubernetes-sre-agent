FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY agent/ ./agent/
COPY frontend/ ./frontend/

# Create a non-root user
RUN useradd --create-home --uid 10001 sreagent \
    && mkdir -p /app/logs \
    && chown -R sreagent:sreagent /app

USER sreagent

EXPOSE 8000

# API health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

# Start FastAPI
CMD ["python", "-m", "uvicorn", "api:app", "--app-dir", "agent", "--host", "0.0.0.0", "--port", "8000"]