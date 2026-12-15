# (사)한국수상레저안전연합회 홈페이지: 정적 사이트를 nginx로 보여 주는 컨테이너
# root가 아닌 사용자로 8080 포트에서 실행돼요. amd64와 arm64(Graviton) 모두 지원해요.
# Docker Hub 내려받기 제한을 피하려고 nginx 공식 이미지의 AWS ECR Public 사본을 써요.
FROM public.ecr.aws/nginx/nginx-unprivileged:stable-alpine

# 기본 설정을 이 저장소의 설정으로 바꿔요.
COPY deploy/nginx/default.conf /etc/nginx/conf.d/default.conf

# 사이트 파일
COPY index.html /usr/share/nginx/html/index.html
COPY assets/ /usr/share/nginx/html/assets/

EXPOSE 8080

# 로컬 docker run에서 쓰는 상태 확인이에요. ECS에서는 로드밸런서 대상 그룹이 /healthz를 확인해요.
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
