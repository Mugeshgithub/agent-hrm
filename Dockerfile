# The API, the daily jobs and the nightly law sync: one image, no secret in it (deploy/start.py reads them when it starts).
FROM python:3.13-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 TZ=Europe/Paris
# AWS's own certificates, so the connection to the database is checked (sslmode=verify-full)
ADD https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem /etc/ssl/rds.pem
RUN chmod 444 /etc/ssl/rds.pem && useradd --uid 10001 --no-create-home app && mkdir /cache && chown app /cache
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER app
ENV HRM_ENV=production HRM_CACHE_DIR=/cache
ENTRYPOINT ["python", "/app/deploy/start.py"]
# no access log: the paths of the tracking, welcome and password pages hold private tokens
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-server-header"]
