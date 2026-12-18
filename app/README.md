# app: 백오피스와 API 컨테이너 (Django)

관리자 화면, 공지와 게시판, 교육일정과 수강신청, 회원을 맡는 서버예요.
Django 5.2(장기 지원판)와 PostgreSQL 17로 만들었어요. 아래 약속을 지켜서 지금의 AWS 구성(ECS Fargate)에
그대로 올라가고, 나중에 EKS에서도 같은 이미지를 쓸 수 있어요.

## 폴더

| 폴더 | 맡는 일 |
| --- | --- |
| `config/` | 설정(`settings.py`, 환경 변수로만 바뀌어요), 주소 연결 |
| `core/` | 상태 확인, JSON API 도구, 잠금 걸고 migrate(`migrate_locked`), 시험(`tests.py`) |
| `accounts/` | 회원가입, 로그인, 내 정보, 보수교육 기한(자격 취득일 + 2년) |
| `edu/` | 교육과정, 교육장, 교육일정(반), 수강신청, 수료증 |
| `community/` | 공지사항, 게시판 4개(합격 후기, 질문, 구인, 자료실), 질문 답변 |

## API

모두 `/api/` 아래에 있어요. 보내는 요청(POST)은 `csrftoken` 쿠키 값을 `X-CSRFToken` 헤더에 넣어야 해요(`GET /api/csrf`로 받아요).

| 주소 | 내용 |
| --- | --- |
| `GET healthz` | 상태 확인 |
| `GET me`, `POST me/update` | 로그인한 내 정보, 고치기 |
| `POST auth/signup`, `auth/login`, `auth/logout` | 가입, 로그인, 로그아웃 |
| `GET courses`, `sessions`, `venues` | 과정, 공개된 교육일정, 교육장 |
| `POST applications` | 수강신청 (회원, 비회원 모두) |
| `GET applications/mine` | 내 신청 (로그인) |
| `POST applications/lookup`, `applications/cancel` | 비회원 신청 찾기(신청번호, 이름, 휴대전화), 취소 |
| `GET certificates`, `certificates/<신청번호>` | 내 수료 목록, 인쇄용 수료증 |
| `GET home` | 첫 화면용 공지 4개와 게시판별 새 글 5개 |
| `GET notices`, `notices/<id>` | 공지 목록(검색, 쪽), 내용 |
| `GET/POST posts`, `GET posts/<id>`, `POST posts/<id>/delete`, `POST posts/<id>/answers` | 게시판 |

## 정해 둔 기본값 (바꿀 수 있어요)

- 로그인: 아이디와 비밀번호. 만 14세 이상만 가입. 본인인증, 카카오나 네이버 로그인, 비밀번호 찾기는 아직 없어요.
- 수강신청: 회원과 비회원 모두. 비회원은 신청번호, 이름, 휴대전화가 모두 맞아야 내역을 찾고 취소할 수 있어요. 같은 반에 같은 휴대전화로 두 번 신청할 수 없고, 정원이 차면 막혀요. 교육 시작 전까지만 스스로 취소할 수 있어요.
- 결제: 실제 결제 연동은 없어요. 신청마다 `입금 전 / 입금 확인 / 해당 없음` 칸만 있고 관리자가 바꿔요.
- 합격 후기, 질문, 구인: 로그인한 회원 누구나 쓰고 바로 보여요. 관리자는 글을 숨길 수 있어요.
- 질문 답변: 관리자 계정(직원, 강사)만 달아요. 관리자 화면이나 질문 글 화면에서 써요.
- 자료실: 관리자만 관리자 화면에서 올려요.
- 수료증: 관리자가 신청을 `수료`로 바꾸면 회원이 인쇄용 예시 양식을 열 수 있어요. 공식 양식은 아직 정하지 않았어요.
- 보수교육 알림: 회원이 넣은 자격 취득일로 기한만 계산해 보여 줘요. 문자나 이메일을 실제로 보내지는 않아요.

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
