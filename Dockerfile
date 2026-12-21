# Sentinel-Ops API + dashboard, for Cloud Run (or any container host). See docs/DEPLOY.md.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8080
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
# Whitelisted in .dockerignore: never the signing private keys (keys/), .env or the lab token.
COPY app app
COPY contracts contracts
COPY frontend frontend
COPY migrations migrations
COPY alembic.ini .
COPY eval eval
RUN useradd --uid 10001 sentinel && chown -R sentinel /srv
USER sentinel
CMD alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
