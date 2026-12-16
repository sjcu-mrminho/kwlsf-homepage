# AWS 서울 리전 ECS Fargate 운영 구성

2026-12-16 기준. 리전은 모두 서울(ap-northeast-2)이에요. 인프라는 Terraform(`infra/`)으로 관리해요.

이 구성은 **백오피스까지 다 만들어진 상태에서 실제 사용자가 쓰는 운영 사이트**를 기준으로 잡았어요.
공개 홈페이지, 관리자 화면(공지/게시판 관리, 신청 접수), DB, 첨부파일 저장소가 모두 들어 있어요.

> 이 문서와 `infra/` 코드는 아직 AWS에 아무것도 만들지 않았어요. `terraform apply`는 만들 리소스와 비용을 확인받은 뒤에 실행해요.

## 1. 구성

```
                 인터넷 (방문자, 관리자)
                        │
               Route 53 (도메인) ─ ACM 인증서
                        │ HTTPS
                     AWS WAF  (공격 패턴, SQL 주입, IP별 요청 수 제한)
                        │
 ┌─ VPC 10.20.0.0/16 ───┼─────────────────────────────────────────────┐
 │ 공개 서브넷 (AZ a, c) ▼                                              │
 │    ALB ── 경로 규칙: /api/*, /admin* → app   그 밖 → web             │
 │    NAT 게이트웨이 (밖으로 나가는 연결만)                              │
 │                                                                      │
 │ 앱 서브넷 (AZ a, c), 공인 IP 없음                                    │
 │    web 작업 ×2  nginx, 0.25 vCPU / 0.5 GB   (ALB에서만 들어옴)        │
 │    app 작업 ×2  백오피스/API, 0.5 vCPU / 1 GB (ALB에서만 들어옴)      │
 │       │ 5432 (app만)            │ S3 게이트웨이 엔드포인트 (무료)    │
 │       ▼                         └─▶ S3 첨부파일 버킷, ECR 이미지 레이어 │
 │ DB 서브넷 (AZ a, c), 인터넷 경로 없음                                │
 │    RDS PostgreSQL db.t4g.micro, 다중 AZ (주 DB + 대기 DB)            │
 └──────────────────────────────────────────────────────────────────────┘
     Secrets Manager: DB 비밀번호(RDS가 관리), 세션 키
     CloudWatch Logs: 모든 컨테이너 로그, DB 로그
GitHub Actions (OIDC, 비밀 키 없음) ─ 이미지 빌드 ─▶ ECR (kwlsf-web, kwlsf-app) ─▶ ECS 서비스 갱신
```

| 부분 | 내용 | Terraform 위치 |
|---|---|---|
| 상태 저장 | S3 버킷 1개 (버전 관리, 암호화, 공개 차단). 잠금은 S3 자체 잠금(`use_lockfile`) | `infra/bootstrap` |
| 네트워크 | VPC, 가용 영역 2곳에 공개/앱/DB 서브넷 각 2개. NAT 1개(기본), S3 게이트웨이 엔드포인트 | `infra/modules/network` |
| 웹 방화벽 | AWS WAF. 기본 공격 패턴, 알려진 악성 입력, SQL 주입, IP당 5분 2,000회 제한 | `infra/modules/waf` |
| 로드밸런서 | ALB. HTTPS(443) + HTTP→HTTPS 이동. 경로로 web/app 나눔. 관리자 화면 IP 제한 선택 | `infra/modules/alb` |
| 컨테이너 | ECS 클러스터 `kwlsf`, 서비스 `web`, `app`. ARM64, 각 2개(가용 영역마다 하나), CPU 60% 넘으면 4개까지 자동 확장, 실패하면 자동 되돌리기 | `infra/modules/ecs_service` |
| DB | RDS PostgreSQL 17, db.t4g.micro, 다중 AZ, gp3 20 GB(100 GB까지 자동 확장), 암호화, SSL 접속만, 백업 7일, 삭제 보호 | `infra/modules/rds` |
| 첨부파일 | 비공개 S3 버킷. 공개 차단, 암호화, HTTPS만, 지운 파일 90일 보관. app 작업 역할만 읽고 씀 | `infra/modules/storage` |
| 이미지 저장 | ECR `kwlsf-web`, `kwlsf-app`. 태그 덮어쓰기 금지, 최근 10개 보관, 취약점 검사 | `infra/modules/ecr` |
| 배포 권한 | GitHub OIDC. 이 저장소 main 브랜치에서만, 두 저장소 올리기와 두 서비스 갱신만 허용 | `infra/modules/github_oidc` |
| 도메인, 비밀, 비용 알림 | ACM 인증서와 Route 53 레코드, 앱 세션 키, 월 예산 알림 메일 | `infra/envs/prod/main.tf` |

### 보안에서 지킨 것

- **들어오는 길은 ALB 하나뿐이에요.** 컨테이너와 DB에는 공인 IP가 없어요. 보안 그룹이 ALB → 작업(8080), app 작업 → DB(5432)만 열어 둬요. web 작업은 DB에 닿지 못해요.
- **DB 서브넷에는 인터넷으로 가는 길 자체가 없어요.**
- **비밀번호와 키는 코드, 저장소, 상태 파일 어디에도 없어요.** DB 비밀번호는 RDS가 Secrets Manager에서 직접 만들고 관리하고, 세션 키는 AWS가 만들어 넣어요(Terraform 쓰기 전용 값). 컨테이너는 시작할 때 환경 변수로만 받아요.
- **관리자 로그인은 HTTPS로만** 열어요. 도메인과 인증서가 없으면 운영 공개를 하지 않아요.
- 관리자 화면을 사무실 IP에서만 열고 싶으면 `admin_allowed_cidrs`에 넣어요. 다른 곳에서 오면 403이에요.
- 저장 데이터는 모두 암호화돼요(RDS, S3, 상태 버킷).

### 가용성

- web, app 작업이 가용 영역 2곳에 하나씩 떠 있어서 한 작업이나 한 영역이 멈춰도 사이트는 계속 열려요.
- DB는 다중 AZ라 주 DB가 멈추면 대기 DB로 1~2분 안에 자동으로 넘어가요.
- NAT는 기본 1개예요. NAT가 있는 영역이 멈추면 **들어오는 요청은 계속 되지만**, 작업이 새로 뜨거나(이미지 받기) 외부 API를 부르는 일이 막혀요. 이것까지 막으려면 `nat_per_az = true`(월 약 $47 추가).

## 2. 배포 흐름

1. main 브랜치에 바뀐 내용이 올라가요.
2. GitHub Actions(`.github/workflows/deploy.yml`)가 OIDC로 배포 역할을 받아요. AWS 키를 GitHub에 저장하지 않아요.
3. ARM 실행기에서 web(최상위 `Dockerfile`)과 app(`app/Dockerfile`) 이미지를 빌드해 ECR에 커밋 SHA 태그로 올려요. app 폴더에 Dockerfile이 생기기 전에는 web만 배포해요.
4. 작업 정의에 새 이미지를 넣어 등록하고 서비스를 갱신해요. 새 작업이 상태 확인을 통과하면 예전 작업이 내려가요(사이트 멈춤 없음). 실패하면 자동으로 이전 버전으로 돌아가요.

워크플로는 지금 **손으로 눌러야만** 돌아요(서비스 하나만 고를 수도 있어요). AWS 준비가 끝나면 `push`(main) 를 더해 자동 배포로 바꿔요.
Terraform은 서비스의 작업 정의와 작업 수 변경을 무시해서, Terraform, GitHub Actions, 자동 확장이 서로 되돌리지 않아요.

백오피스 컨테이너가 지켜야 할 약속(포트, 상태 확인 주소, 환경 변수)은 `app/README.md`에 있어요.

## 3. 처음 만드는 순서 (확인받은 뒤)

1. **상태 버킷**: `infra/bootstrap`에서 `terraform init` → `terraform apply -var state_bucket_name=<버킷 이름>`. 이 폴더만 로컬 상태를 써요.
2. **본 환경 초기화**: `infra/envs/prod`에서 `backend.hcl.example`을 `backend.hcl`로, `terraform.tfvars.example`을 `terraform.tfvars`로 복사해 채우고 `terraform init -backend-config=backend.hcl`.
3. **이미지 저장소만 먼저**: `terraform apply -target=module.ecr_web -target=module.ecr_app`.
4. **첫 이미지 올리기**: 내 컴퓨터에서 web, app 이미지를 `linux/arm64`로 빌드해 태그 `bootstrap`으로 두 저장소에 올려요.
5. **나머지 전부**: `terraform apply`. 만들어질 리소스 목록과 비용을 다시 확인하고 실행해요. RDS 다중 AZ 생성에 15~25분쯤 걸려요.
6. **GitHub 변수 넣기**: `terraform output github_deploy_role_arn` 값을 저장소 변수 `AWS_DEPLOY_ROLE_ARN`에 넣어요. 이후 배포는 워크플로로 해요.
7. **확인**: `terraform output site_url` 주소에서 홈페이지, `/admin` 로그인, 첨부파일 올리기를 확인해요.
8. **잠금 파일**: `terraform providers lock -platform=darwin_arm64 -platform=linux_amd64`로 `.terraform.lock.hcl`을 만들어 커밋해요.

`terraform.tfvars`, `backend.hcl`, 상태 파일은 `.gitignore`에 들어 있어요. 이 저장소는 공개 저장소라 계정 정보가 올라가지 않게 해 둔 거예요.

지우기: 로드밸런서와 DB는 삭제 보호가 켜져 있고, 첨부파일 버킷은 Terraform이 지우지 못하게 막아 뒀어요. 실수로 사이트와 데이터를 날리지 않게 하려는 거예요.

## 4. 도메인과 HTTPS

- 운영 공개 전에 꼭 정해야 해요. 지금 쓰는 kwlsf.or.kr의 DNS를 누가 관리하는지 연합회 도메인 담당자의 확인이 필요해요.
- **Route 53으로 옮기는 경우**: 호스팅 영역을 만들고 `domain_name`, `extra_domain_names`, `route53_zone_id`를 넣으면 인증서와 레코드를 Terraform이 만들어요.
- **지금 DNS를 그대로 쓰는 경우**: ACM 인증서 검증용 CNAME과 ALB를 가리키는 CNAME(`terraform output alb_dns_name`)을 그쪽에서 직접 넣어야 해요. 이 경우 Terraform 코드를 조금 바꿔야 해요.

## 5. 월 예상 비용 (USD)

AWS 공식 가격표(Price List API, 서울 리전, 2026-12-15~16 조회) 기준, 한 달 730시간, 모든 것이 늘 켜져 있다고 보고 계산했어요.

| 단가 | 서울 리전 |
|---|---|
| Fargate ARM vCPU / GB | $0.03725 / $0.00409 (시간당) |
| ALB | $0.0225 (시간당) + LCU $0.008 (LCU-시간당) |
| NAT 게이트웨이 | $0.059 (시간당) + 처리 데이터 $0.059/GB |
| 공인 IPv4 | $0.005 (주소 1개, 시간당) |
| RDS PostgreSQL db.t4g.micro | 단일 AZ $0.025, 다중 AZ $0.051 (시간당) |
| RDS gp3 저장소 | 단일 AZ $0.131, 다중 AZ $0.262 (GB-월) |
| AWS WAF | 웹 ACL $5, 규칙 $1 (월), 요청 100만 건당 $0.60 |
| Secrets Manager | $0.40 (비밀 1개, 월) |
| CloudWatch Logs | 수집 $0.76/GB, 보관 $0.0314/GB-월 |
| ECR 저장 | $0.10 (GB-월) |
| Route 53 호스팅 영역 | $0.50 (월) |

### 기본 운영 구성: 약 $180

| 항목 | 계산 | 월 |
|---|---|---|
| web 작업 2개 (ARM, 0.25 vCPU / 0.5 GB) | 2 × (0.25×0.03725 + 0.5×0.00409) × 730 | $16.58 |
| app 작업 2개 (ARM, 0.5 vCPU / 1 GB) | 2 × (0.5×0.03725 + 1×0.00409) × 730 | $33.17 |
| ALB 시간 요금 | 0.0225 × 730 | $16.43 |
| ALB LCU | 방문이 많지 않다고 보고 평균 0.3~1 LCU | $2~6 |
| ALB 공인 IPv4 2개 | 2 × 0.005 × 730 | $7.30 |
| NAT 게이트웨이 1개 + 공인 IP | (0.059 + 0.005) × 730 | $46.72 |
| NAT 처리 데이터 | 이미지 레이어는 S3 엔드포인트로 빠져서 로그, API 호출 정도 | $1 안팎 |
| RDS db.t4g.micro 다중 AZ | 0.051 × 730 | $37.23 |
| RDS gp3 20 GB 다중 AZ | 20 × 0.262 | $5.24 |
| AWS WAF (웹 ACL 1 + 규칙 4 + 요청) | 5 + 4 + 요청 100만 건 0.60 | 약 $9.60 |
| Secrets Manager 비밀 2개 | 2 × 0.40 | $0.80 |
| CloudWatch Logs | 작업 4개와 DB 로그, 한 달 1~3 GB | $1~3 |
| ECR, S3 첨부파일, Route 53 | | 약 $1 |
| **합계** | | **약 $178~185** |

작업 수가 자동 확장으로 늘어나는 시간만큼 Fargate 요금이 더 붙어요(작업 하나가 하루 종일 더 떠 있으면 web $0.27, app $0.55).

### 설정마다 바뀌는 금액

| 설정 (`terraform.tfvars`) | 월 변화 | 포기하는 것 |
|---|---|---|
| `db_multi_az = false` | 약 −$21.6 | DB가 멈추면 다시 살아날 때까지 관리자 화면과 신청 접수가 멈춰요 (수 분~수십 분) |
| `app_desired_count = 1` | −$16.58 | app 작업이 죽으면 새로 뜰 때까지 1~2분 관리자 화면이 멈춰요 |
| `web_desired_count = 1` | −$8.29 | web 작업이 죽으면 새로 뜰 때까지 1~2분 홈페이지가 멈춰요 |
| `enable_waf = false` | 약 −$9.6 | 웹 방화벽 없이 열려요 |
| 위 네 가지 모두 | **약 $124** | |
| `nat_per_az = true` | +$46.72 | (더 튼튼해짐) 한 가용 영역이 멈춰도 밖으로 나가는 연결 유지 |
| `db_instance_class = "db.t4g.small"` | 다중 AZ 기준 +$37.23 | (더 빠름) 사용자가 많아져 DB가 느려질 때 |

### 지난 계획(약 $80~85)과 달라진 이유

| 바뀐 것 | 월 |
|---|---|
| NAT 게이트웨이 추가 (작업을 비공개 서브넷으로) | +$46.7 |
| 작업에 공인 IP를 주지 않음 | −$7.3 |
| web, app 작업을 각 2개로 | +$24.9 |
| DB 다중 AZ | +$21.6 |
| WAF 추가 | +$9.6 |

### 더 싸게 할 수 있는 방법

- **NAT 대신 VPC 인터페이스 엔드포인트**: ECR(2개), CloudWatch Logs, Secrets Manager 엔드포인트를 두면 NAT 없이도 돌아요. 하지만 엔드포인트 하나가 영역당 $0.013/시간이라 4개 × 2 영역이면 월 약 $76으로 NAT보다 비싸고, 문자/메일 발송 같은 외부 API를 부를 수 없어요. 그래서 NAT를 골랐어요.
- **1년 약정**: 사용량이 일정해지면 Fargate는 Compute Savings Plans, RDS는 예약 인스턴스로 요금을 낮출 수 있어요. 할인율은 확인하지 않았어요.
- **시험용 환경은 따로**: 개발과 시험은 단일 AZ DB, 작업 1개, WAF 없이 둔 별도 환경(`infra/envs/staging` 같은)으로 두고, 쓰지 않을 때 작업 수를 0으로 내리면 훨씬 싸요.

### 확인하지 못한 것

- 실제 방문량에 따른 ALB LCU, WAF 요청 수, 데이터 전송 요금. 방문이 적으면 작지만 정확한 값은 몇 주 써 봐야 알아요.
- 계정에 남은 무료 크레딧이나 프리 티어 여부.
- 한국 계정에 붙는 부가세(10%)가 청구서에 어떻게 나오는지. 위 금액은 부가세 전이에요.
- Savings Plans, 예약 인스턴스 할인율.
- 환율. 위 금액은 모두 달러예요.

## 6. 나중에 EKS + Istio 학습

같은 이미지(web, app)를 그대로 쓸 수 있어요. 학습용 클러스터는 운영과 다른 Terraform 환경(`infra/envs/lab` 같은)과 다른 VPC에 두고, 공부가 끝나면 통째로 지워요. 운영 DB에는 연결하지 않아요.
