variable "region" {
  type    = string
  default = "ap-northeast-2" # 서울
}

variable "name" {
  description = "리소스 이름 앞에 붙는 말"
  type        = string
  default     = "kwlsf"
}

variable "github_repository" {
  type    = string
  default = "sjcu-mrminho/kwlsf-homepage"
}

variable "create_github_oidc_provider" {
  description = "계정에 GitHub OIDC 공급자가 이미 있으면 false"
  type        = bool
  default     = true
}

variable "image_tag" {
  description = "서비스를 처음 만들 때 쓸 이미지 태그 (이후 배포는 GitHub Actions가 바꿔요)"
  type        = string
  default     = "bootstrap"
}

# ---- 도메인과 HTTPS ----
variable "domain_name" {
  description = "사이트 도메인 (예: www.kwlsf.or.kr). 운영 공개 전에 꼭 정해야 해요(관리자 로그인은 HTTPS로만)"
  type        = string
  default     = null
}

variable "extra_domain_names" {
  description = "같은 사이트로 받을 다른 이름 (예: kwlsf.or.kr)"
  type        = list(string)
  default     = []
}

variable "route53_zone_id" {
  description = "domain_name 이 들어 있는 Route 53 호스팅 영역 ID"
  type        = string
  default     = null
}

# ---- 네트워크 ----
variable "nat_per_az" {
  description = "가용 영역마다 NAT를 둘지. false면 NAT 1개(한 영역 장애 때 밖으로 나가는 연결이 끊길 수 있어요)"
  type        = bool
  default     = false
}

# ---- 보안 ----
variable "enable_waf" {
  type    = bool
  default = true
}

variable "admin_allowed_cidrs" {
  description = "관리자 화면을 열 수 있는 IP 대역 (예: 사무실 고정 IP \"203.0.113.10/32\"). 비우면 제한 없음"
  type        = list(string)
  default     = []
}

variable "deletion_protection" {
  description = "로드밸런서와 DB를 실수로 지우지 못하게 막아요"
  type        = bool
  default     = true
}

# ---- web (공개 홈페이지) ----
variable "web_cpu" {
  type    = number
  default = 256 # 0.25 vCPU
}

variable "web_memory" {
  type    = number
  default = 512 # 0.5 GB
}

variable "web_desired_count" {
  type    = number
  default = 2
}

variable "web_max_count" {
  type    = number
  default = 4
}

# ---- app (백오피스와 API) ----
variable "app_port" {
  type    = number
  default = 8080
}

variable "app_health_check_path" {
  description = "app 컨테이너가 200을 돌려주는 상태 확인 주소"
  type        = string
  default     = "/api/healthz"
}

variable "app_cpu" {
  type    = number
  default = 512 # 0.5 vCPU
}

variable "app_memory" {
  type    = number
  default = 1024 # 1 GB
}

variable "app_desired_count" {
  type    = number
  default = 2
}

variable "app_max_count" {
  type    = number
  default = 4
}

variable "app_secret_version" {
  description = "앱 비밀 값을 새로 만들 때 1씩 올려요 (올리면 로그인한 사람들이 다시 로그인해야 해요)"
  type        = number
  default     = 1
}

# ---- DB ----
variable "db_instance_class" {
  type    = string
  default = "db.t4g.micro"
}

variable "db_multi_az" {
  description = "다른 가용 영역에 대기 DB를 둬요. 운영은 true를 권해요"
  type        = bool
  default     = true
}

variable "db_storage_gb" {
  type    = number
  default = 20
}

# ---- 운영 ----
variable "container_insights" {
  description = "ECS 상세 지표(추가 요금). 문제를 찾을 때만 켜도 돼요"
  type        = bool
  default     = false
}

variable "budget_alert_email" {
  description = "월 예상 비용이 예산의 80%를 넘으면 알림을 받을 메일 (terraform.tfvars 에만 적어요)"
  type        = string
  default     = null
}

variable "monthly_budget_usd" {
  type    = number
  default = 250
}
