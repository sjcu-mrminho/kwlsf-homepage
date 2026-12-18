# 백오피스와 API 서버 (Django). app/README.md의 약속: 8080 포트, /api/healthz, root가 아닌 사용자, ARM64.
# python 공식 이미지는 amd64와 arm64를 모두 지원해서 맥(Apple 칩)과 AWS Graviton에서 그대로 돌아요.
ARG PYTHON_IMAGE=python:3.13-slim
FROM ${PYTHON_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    STATIC_ROOT=/srv/static

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# 관리자 화면 CSS, JS를 모아 둬요 (DB 없이 돌아가는 단계)
RUN SESSION_SECRET=build-only APP_ENV=build python manage.py collectstatic --noinput \
    && useradd --uid 10001 --create-home appuser \
    && mkdir -p /app/media && chown -R appuser /app/media

USER appuser
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/api/healthz',timeout=2).status==200 else 1)"

ENTRYPOINT ["/app/entrypoint.sh"]
