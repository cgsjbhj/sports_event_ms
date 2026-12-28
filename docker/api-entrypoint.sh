#!/bin/sh
# 后端容器的入口：先把数据库结构迁移到最新，再启动 Gunicorn。
# 副本数为 1，每次发布只有新 Pod 的这一个进程执行迁移，不会并发迁移。
set -eu

python manage.py migrate --noinput

exec gunicorn sports_event_ms.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-2}" \
    --threads "${GUNICORN_THREADS:-2}" \
    --timeout 60 \
    --graceful-timeout 30 \
    --access-logfile - \
    --error-logfile -
