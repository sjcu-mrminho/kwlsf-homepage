# AWS 서울 리전 ECS Fargate 배포 계획

2026-12-16 기준. 리전은 모두 서울(ap-northeast-2)이에요. 인프라는 Terraform(`infra/`)으로 관리해요.

> 이 문서와 `infra/` 코드는 아직 AWS에 아무것도 만들지 않았어요. `terraform apply`는 만들 리소스와 비용을 확인받은 뒤에 실행해요.

## 1. 구성

```
인터넷 ─▶ Route 53 (도메인) ─▶ ALB (HTTPS, ACM 인증서)
                                  │  /healthz 로 상태 확인
                                  ▼
                       ECS Fargate 서비스 "web" (ARM64, 0.25 vCPU / 0.5 GB)
                       nginx 컨테이너 (이 저장소의 Dockerfile)
                                  ▲
GitHub Actions (OIDC, 비밀 키 없음) ─ 이미지 빌드 ─▶ ECR ─┘
```

| 부분 | 내용 | Terraform 위치 |
|---|---|---|
| 상태 저장 | S3 버킷 1개 (버전 관리, 암호화, 공개 차단). 잠금은 S3 자체 잠금(`use_lockfile`), DynamoDB 없음 | `infra/bootstrap` |
| 네트워크 | VPC, 공개 서브넷 2개(가용 영역 2곳), DB용 비공개 서브넷 2개. NAT 게이트웨이 없음 | `infra/modules/network` |
| 이미지 저장 | ECR 저장소 `kwlsf-web`, 태그 덮어쓰기 금지, 최근 10개만 보관, 올릴 때 취약점 검사 | `infra/modules/ecr` |
| 로드밸런서 | ALB. 도메인이 정해지면 HTTPS(443) + HTTP→HTTPS 이동, 그 전에는 HTTP만 | `infra/modules/alb` |
| 컨테이너 실행 | ECS 클러스터 `kwlsf`, 서비스 `web`, ARM64 작업 1개, 실패 시 자동 되돌리기, 로그 14일 보관 | `infra/modules/ecs_service` |
| 배포 권한 | GitHub OIDC 공급자와 배포 역할. 이 저장소의 main 브랜치에서만, ECR 올리기와 이 서비스 갱신만 허용 | `infra/modules/github_oidc` |
| 인증서와 도메인 | `domain_name`과 `route53_zone_id`를 넣으면 ACM 인증서(DNS 검증)와 A 레코드를 만듦 | `infra/envs/prod/main.tf` |

비용을 줄이려고 고른 것:

- **NAT 게이트웨이를 쓰지 않아요.** 컨테이너에 공인 IP를 주고, 보안 그룹은 ALB에서 오는 8080 포트만 받아요. NAT를 쓰면 시간당 요금이 붙어 월 수십 달러가 더 들어요.
- **ARM64(Graviton)** 로 실행해요. 같은 크기에서 x86보다 약 20% 싸요.
- **가장 작은 크기**(0.25 vCPU, 0.5 GB)로 시작해요. 정적 사이트에는 충분해요.
- **Container Insights는 끄고**, 로그는 14일만 보관해요.

## 2. 배포 흐름

1. main 브랜치에 바뀐 내용이 올라가요.
2. GitHub Actions(`.github/workflows/deploy.yml`)가 OIDC로 배포 역할을 받아요. AWS 키를 GitHub에 저장하지 않아요.
3. ARM 실행기에서 이미지를 빌드해 ECR에 커밋 SHA 태그로 올려요.
4. 현재 작업 정의에 새 이미지를 넣어 등록하고 서비스를 갱신해요. 새 작업이 `/healthz`를 통과하면 예전 작업이 내려가요. 실패하면 자동으로 이전 버전으로 돌아가요.

워크플로는 지금 **손으로 눌러야만** 돌아요. AWS 준비가 끝나면 `push`(main) 를 더해 자동 배포로 바꿔요.
Terraform은 서비스의 작업 정의 변경을 무시해서, Terraform과 GitHub Actions가 서로 이미지를 되돌리지 않아요.

## 3. 처음 만드는 순서 (확인받은 뒤)

먼저 상태 버킷이 있어야 해요. 이 순서로 해요.

1. **상태 버킷**: `infra/bootstrap`에서 `terraform init` → `terraform apply -var state_bucket_name=<버킷 이름>`. 이 폴더만 로컬 상태를 써요.
2. **본 환경 초기화**: `infra/envs/prod`에서 `backend.hcl.example`을 `backend.hcl`로 복사해 버킷 이름을 적고 `terraform init -backend-config=backend.hcl`.
3. **이미지 없이 먼저 만들기**: `terraform apply -var web_desired_count=0`. 처음에는 ECR에 이미지가 없으므로 작업 0개로 만들어요.
4. **GitHub 변수 넣기**: `terraform output github_deploy_role_arn` 값을 저장소 변수 `AWS_DEPLOY_ROLE_ARN`에 넣어요.
5. **첫 이미지 배포**: GitHub Actions에서 deploy 워크플로를 손으로 실행해요.
6. **작업 켜기**: `terraform apply`(기본값 작업 1개). `terraform output site_url` 주소로 확인해요.
7. **잠금 파일**: 첫 `terraform init` 뒤 `terraform providers lock -platform=darwin_arm64 -platform=linux_amd64`로 `.terraform.lock.hcl`을 만들어 커밋해요.

`terraform.tfvars`, `backend.hcl`, 상태 파일은 `.gitignore`에 들어 있어요. 이 저장소는 공개 저장소라 계정 정보가 올라가지 않게 해 둔 거예요.

## 4. 도메인과 HTTPS

- 지금 쓰는 kwlsf.or.kr의 DNS를 누가 관리하는지에 따라 달라요. 연합회 도메인 담당자의 확인이 필요해요.
- **Route 53으로 옮기는 경우**: 호스팅 영역을 만들고 `domain_name`, `route53_zone_id`를 넣으면 인증서와 레코드를 Terraform이 만들어요.
- **지금 DNS를 그대로 쓰는 경우**: ACM 인증서 검증용 CNAME과 ALB를 가리키는 CNAME을 그쪽에서 직접 넣어야 해요. 이 경우 Terraform 코드를 조금 바꿔야 해요.
- 오픈 전에는 ALB 주소(HTTP)나 시험용 하위 도메인으로 먼저 확인하는 걸 권해요.

## 5. 백오피스가 붙을 때

같은 VPC, 같은 ALB, 같은 클러스터에 더해요.

- **관리자/API 컨테이너**: 두 번째 ECS 서비스(예: ARM64 0.5 vCPU / 1 GB). ALB에 `/admin`, `/api` 경로 규칙과 대상 그룹을 더해요.
- **DB**: RDS PostgreSQL `db.t4g.micro` 단일 AZ, gp3 20 GB, 비공개 서브넷, 웹/관리자 작업 보안 그룹에서만 접속. 비밀번호는 Secrets Manager가 관리(`manage_master_user_password`).
- **첨부파일**: 비공개 S3 버킷, 작업 역할에 그 버킷 권한만.
- **나중에 EKS + Istio 학습**: 같은 이미지를 그대로 쓸 수 있어요. 학습용 클러스터는 실제 서비스와 다른 Terraform 환경(`infra/envs/lab` 같은)으로 두면 실제 사이트에 영향이 없어요.

## 6. 월 예상 비용 (USD)

AWS 공식 가격표(Price List API, 서울 리전, 2026-12-15 조회) 기준, 한 달 730시간, 작업과 DB가 늘 켜져 있다고 보고 계산했어요.

| 단가 | 서울 리전 |
|---|---|
| Fargate ARM vCPU / GB | $0.03725 / $0.00409 (시간당) |
| Fargate x86 vCPU / GB | $0.04656 / $0.00511 (시간당) |
| ALB | $0.0225 (시간당) + LCU $0.008 (LCU-시간당) |
| 공인 IPv4 | $0.005 (주소 1개, 시간당) |
| RDS PostgreSQL db.t4g.micro | 단일 AZ $0.025, 다중 AZ $0.051 (시간당) |
| RDS gp3 저장소 | $0.131 (GB-월) |
| ECR 저장 | $0.10 (GB-월) |
| CloudWatch Logs | 수집 $0.76/GB, 보관 $0.0314/GB-월 |
| Secrets Manager | $0.40 (비밀 1개, 월) |
| Route 53 호스팅 영역 | $0.50 (월) |

### 1단계: 정적 사이트만 (약 $38~40)

| 항목 | 계산 | 월 |
|---|---|---|
| Fargate 작업 1개 (ARM, 0.25 vCPU / 0.5 GB) | (0.25×0.03725 + 0.5×0.00409) × 730 | $8.29 |
| ALB 시간 요금 | 0.0225 × 730 | $16.43 |
| ALB LCU | 방문이 적다고 보고 평균 0.2~0.5 LCU | $1~3 |
| 공인 IPv4 3개 (ALB 2 + 작업 1) | 3 × 0.005 × 730 | $10.95 |
| Route 53 호스팅 영역 (Route 53을 쓸 때) | | $0.50 |
| ECR, 로그, 상태 버킷 | 이미지 수십 MB, 로그 수백 MB | $1 미만 |
| **합계** | | **약 $38~40** |

### 2단계: 백오피스 추가 (약 $80~85)

| 항목 | 계산 | 월 |
|---|---|---|
| 웹 작업 1개 (위와 같음) | | $8.29 |
| 관리자/API 작업 1개 (ARM, 0.5 vCPU / 1 GB) | (0.5×0.03725 + 1×0.00409) × 730 | $16.58 |
| ALB (같은 것 공유) + LCU | | $17~19 |
| 공인 IPv4 4개 (ALB 2 + 작업 2) | 4 × 0.005 × 730 | $14.60 |
| RDS PostgreSQL db.t4g.micro 단일 AZ | 0.025 × 730 | $18.25 |
| RDS gp3 20 GB | 20 × 0.131 | $2.62 |
| Secrets Manager 비밀 2개 | | $0.80 |
| S3 첨부파일, 로그, ECR, Route 53 | | $2~3 |
| **합계** | | **약 $80~85** |

가용성을 높이면 더해지는 것:

- RDS 다중 AZ: 인스턴스만 월 약 $19 더(0.051 vs 0.025), 저장소도 두 배 정도.
- 웹 작업 2개로 늘리기: 작업 하나에 월 약 $12 (Fargate $8.29 + 공인 IPv4 $3.65).

### 더 싸게 할 수 있는 설정

- **Fargate Spot** (`use_fargate_spot = true`): 더 싸지만 AWS가 작업을 회수하면 잠깐 끊길 수 있어요. 학습용이나 시험용 환경에 맞아요.
- **1년 약정(Compute Savings Plans)**: 사용량이 일정해지면 Fargate 요금을 낮출 수 있어요. 할인율은 따로 확인하지 않았어요.
- **1단계에서 가장 큰 고정비는 ALB와 공인 IPv4**(합쳐서 약 $27)예요. 정적 사이트만 놓고 보면 S3 + CloudFront가 훨씬 싸요. Fargate를 고른 이유(백오피스와 컨테이너 학습)가 있으니, 1단계 비용은 이 점을 알고 감수하는 비용이에요.

### 확인하지 못한 것

- 실제 방문량에 따른 ALB LCU와 데이터 전송 요금. 방문이 적으면 작지만 정확한 값은 몇 주 써 봐야 알아요.
- 계정에 남은 무료 크레딧이나 프리 티어 여부.
- 한국 계정에 붙는 부가세(10%)가 청구서에 어떻게 나오는지.
- Fargate Spot 실제 할인율과 Savings Plans 할인율.
- 환율. 위 금액은 모두 달러예요.
