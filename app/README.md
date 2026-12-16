# app: 백오피스와 API 컨테이너

관리자 화면, 공지/게시판 관리, 신청 접수를 맡는 서버가 이 폴더에 들어와요.
어떤 언어와 프레임워크로 만들든, 아래 약속만 지키면 지금의 AWS 구성(ECS Fargate)에
그대로 올라가고, 나중에 EKS에서도 같은 이미지를 쓸 수 있어요.

## 컨테이너 약속

| 항목 | 값 |
| --- | --- |
| Dockerfile 위치 | `app/Dockerfile` (빌드 기준 폴더도 `app/`) |
| CPU 종류 | ARM64 (`linux/arm64`) |
| 받는 포트 | 8080 |
| 상태 확인 | `GET /api/healthz` 가 200 |
| 맡는 경로 | `/api/*`, `/admin`, `/admin/*` (나머지는 web이 받아요) |
| 실행 사용자 | root가 아닌 사용자 |
| 로그 | 표준 출력/표준 에러로 (CloudWatch Logs로 모여요) |
| 파일 저장 | 컨테이너 디스크에 두지 않고 S3(`UPLOAD_BUCKET`)에 |
| 세션 | 컨테이너 메모리가 아니라 DB나 서명된 쿠키에 (작업이 2개 이상 떠 있어요) |

## 실행 때 들어오는 환경 변수

| 이름 | 내용 |
| --- | --- |
| `APP_ENV` | `production` |
| `DB_HOST`, `DB_PORT`, `DB_NAME` | RDS PostgreSQL 주소 |
| `DB_USER`, `DB_PASSWORD` | Secrets Manager에서 넣어 줘요 (RDS가 관리하는 비밀번호) |
| `DB_SSLMODE` | `require` (DB는 SSL 접속만 받아요) |
| `UPLOAD_BUCKET` | 첨부파일 S3 버킷 이름 |
| `AWS_REGION` | `ap-northeast-2` |
| `SESSION_SECRET` | 로그인 세션 서명 키 (Secrets Manager) |
| `PUBLIC_BASE_URL` | 사이트 주소 |

AWS 자격 증명은 넣지 않아요. 앱은 작업 역할로 S3에 접근하고, AWS SDK가 알아서 찾아 써요.

## 주의

- DB 비밀번호는 RDS가 주기적으로 바꿀 수 있어요. 바뀌면 작업을 새로 띄워야 새 값이 들어가요
  (`aws ecs update-service --force-new-deployment`). 연결이 끊기면 다시 붙는 코드가 있으면 좋아요.
- DB 구조 변경(마이그레이션)은 앱이 시작할 때 한 번 돌리거나, 배포 전에 따로 돌려요.
  작업이 2개라 동시에 돌지 않게 잠금을 걸어 주세요.
