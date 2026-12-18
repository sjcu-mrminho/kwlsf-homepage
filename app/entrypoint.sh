#!/bin/sh
# 시작할 때 DB 구조를 맞추고(잠금을 걸어 한 번만) 서버를 띄워요.
set -e

python manage.py migrate_locked

if [ "${APP_ENV:-local}" = "local" ]; then
  # 내 컴퓨터: 코드를 고치면 바로 다시 읽어요.
  exec python manage.py runserver 0.0.0.0:8080
fi

exec gunicorn config.wsgi:application \
  --bind 0.0.0.0:8080 \
  --workers "${WEB_WORKERS:-3}" \
  --access-logfile - \
  --forwarded-allow-ips "*"
