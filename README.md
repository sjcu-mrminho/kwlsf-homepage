# kwlsf-homepage

(사)한국수상레저안전연합회 수상구조사 교육 홈페이지예요. 교육 모집과 신청, 수강생과 회원 관리(마이페이지), 후기와 질문 같은 커뮤니티를 함께 담았어요.

- 화면(web): `index.html`, `assets/` 를 nginx가 보여 줘요.
- 백엔드(app): `app/` 의 Django. 관리자 화면은 `/admin`, 화면이 쓰는 데이터는 `/api/` 예요. 자세한 내용은 `app/README.md`.
- DB: PostgreSQL 17 (운영에서는 AWS RDS, 내 컴퓨터에서는 컨테이너).

## 내 컴퓨터에서 띄우기 (Docker)

Docker Desktop이 켜져 있어야 해요.

```
git clone https://github.com/sjcu-mrminho/kwlsf-homepage.git
cd kwlsf-homepage
cp .env.example .env
docker compose up --build
```

처음에는 이미지를 받느라 몇 분 걸려요. `app-1  | Starting development server` 줄이 보이면 준비된 거예요.

- 홈페이지: http://localhost:8080
- 관리자 화면: http://localhost:8080/admin

관리자 계정은 새 터미널 창에서 이 폴더로 가서 한 번 만들어요. 아이디, 이메일, 비밀번호를 물어봐요.

```
docker compose exec app python manage.py createsuperuser
```

시험용 [예시] 교육일정과 공지를 넣고 싶으면 아래를 실행해요. 관리자 화면에서 지울 수 있어요.

```
docker compose exec app python manage.py seed_sample
```

### 새 코드를 받았을 때

```
git pull
docker compose up --build
```

`--build` 를 붙여야 관리자 화면 CSS와 새 DB 변경이 들어가요. DB에 있던 데이터는 그대로 남아요.

### 자주 쓰는 명령

| 하고 싶은 일 | 명령 |
| --- | --- |
| 끄기 (데이터는 남아요) | `docker compose down` |
| 뒤에서 켜기 | `docker compose up -d --build` |
| 백엔드 로그 보기 | `docker compose logs -f app` |
| 시험 돌리기 | `docker compose exec app python manage.py test` |
| 모델을 바꾼 뒤 DB 구조 파일 만들기 | `docker compose exec app python manage.py makemigrations` |
| DB까지 모두 지우고 처음부터 | `docker compose down -v` (되돌릴 수 없어요) |

- `app/` 코드를 고치면 백엔드가 알아서 다시 읽어요. `index.html`, `assets/` 를 고치면 브라우저에서 새로고침만 하면 돼요.
- DB 도구(DBeaver, TablePlus 등)로 보려면 `127.0.0.1:5433`, 사용자 `kwlsf`, DB `kwlsf`, 비밀번호는 `.env` 의 `DB_PASSWORD` 예요.
- 8080 포트를 이미 다른 프로그램이 쓰면 `.env` 의 `WEB_PORT` 를 바꿔요.

### GitHub에 올라가지 않는 것

`.gitignore` 에 넣어 두었어요.

- `.env` (DB 비밀번호, 세션 키). 예시는 `.env.example` 만 올라가요.
- DB 데이터와 올린 첨부파일: Docker 볼륨(`db-data`, `media`)에 있어서 저장소 폴더에 생기지 않아요. 혹시 폴더로 생기는 `app/media/`, `pgdata/`, 백업 파일(`*.dump`, `*.sql.gz`)도 빼 두었어요.
- 내 컴퓨터용 설정: `docker-compose.override.yml`, 편집기 설정(`.vscode/`, `.idea/`), 파이썬 캐시.

## 파일

- `index.html`: 머리글, 메뉴, 바닥글이 있는 뼈대
- `assets/css/style.css`: 글꼴, 색, 배치
- `assets/js/site.js`: 메뉴(`M`), 안내 페이지 내용(`P`), 데이터를 불러오는 화면(`D`), 주소(#m2-2 같은) 이동
- `docker-compose.yml`, `.env.example`, `deploy/nginx/local.conf`: 내 컴퓨터에서 띄우는 설정
- `Dockerfile`, `deploy/nginx/default.conf`: 운영용 화면 컨테이너
- `app/`: 백엔드

## AWS 배포 (준비 중)

백오피스까지 붙은 실제 운영 구성을 기준으로 잡았어요 (서울 리전, 월 약 $180).

- `docs/deploy-aws-fargate.md`: 구성, 보안, 배포 순서, 월 예상 비용
- `infra/`: Terraform 코드 (상태 버킷 `bootstrap`, 운영 환경 `envs/prod`, 모듈 `modules/`)
- `app/README.md`: 백오피스 컨테이너가 지켜야 할 약속 (포트, 상태 확인, 환경 변수)
- `.github/workflows/deploy.yml`: web, app 이미지를 ECR에 올리고 ECS 서비스를 바꾸는 배포 작업 (지금은 손으로만 실행)

아직 AWS에는 아무것도 만들지 않았어요. 기능을 다 만든 뒤에 올려요.

## 디자인

- 글꼴: Gothic A1 하나. 색: 남색 `#13314a`, 빨강 `#d93a2b`, 노랑 `#ffc933`, 물색 `#d4ecef`
- 메뉴: 교육과정, 일정·신청, 커뮤니티, 마이페이지, 안내. 휴대폰에서는 전체 메뉴 버튼으로 열어요.
- 노란 점선 상자는 내용을 채우거나 정해야 하는 곳이에요.

## 확인이 필요한 점

- 로고와 사진은 자리표시예요.
- 수상구조사 2급 사전교육과 응급처치요원 교육비, 교육장 목록, 보수교육 세부, 강사 정보가 아직 없어요.
- 이용약관, 개인정보처리방침, 동의 문구와 보관 기간을 정해야 해요.
- 본인인증, 결제, 문자 발송, 비밀번호 찾기를 붙일지 정해야 해요.
