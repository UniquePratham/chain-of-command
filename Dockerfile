FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first so the layer is cached across code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY coc ./coc
COPY fixtures ./fixtures
COPY profiles.json ./profiles.json

# The default profile needs no key, which is what the submission rules require.
# Profiles are read from a file rather than an inline ENV value: Docker's ENV
# parsing strips the quotes out of inline JSON, which silently breaks them.
ENV COC_PROFILE=keyless \
    COC_TRANSPORT=streamable-http \
    COC_DB=/tmp/coc_runs.db \
    COC_PROFILES_FILE=/app/profiles.json \
    PORT=8080
EXPOSE 8080

# Most hosts inject $PORT; fall back to 8080 for a plain docker run.
CMD ["sh", "-c", "uvicorn coc.http_app:app --host 0.0.0.0 --port ${PORT:-8080}"]
