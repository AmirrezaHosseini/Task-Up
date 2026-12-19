FROM python:3.13-slim AS api
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/taskup/apps/api
COPY apps/api/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt gunicorn==27.0.1 \
    && mkdir -p /srv/taskup/.local \
    && chown 10001:10001 /srv/taskup/.local
COPY apps/api/ ./
USER 10001:10001
CMD ["sh", "-ec", "python manage.py migrate --noinput && exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers 2 --threads 4 --error-logfile -"]

FROM node:24-bookworm-slim AS client
WORKDIR /src
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci --include=dev
COPY apps/web/ ./
RUN npm run build

FROM caddy:2.11-alpine AS web
COPY infra/Caddyfile /etc/caddy/Caddyfile
COPY --from=client /src/.output/public/ /srv/taskup/
