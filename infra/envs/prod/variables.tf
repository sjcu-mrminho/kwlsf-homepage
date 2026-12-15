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
  description = "처음 서비스를 만들 때 쓸 이미지 태그 (이후 배포는 GitHub Actions가 바꿔요)"
  type        = string
  default     = "bootstrap"
}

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
  default = 1
}

variable "use_fargate_spot" {
  type    = bool
  default = false
}

variable "domain_name" {
  description = "사이트 도메인 (예: www.example.or.kr). 정해지기 전에는 null 로 두면 HTTP로만 열려요"
  type        = string
  default     = null
}

variable "route53_zone_id" {
  description = "domain_name 이 들어 있는 Route 53 호스팅 영역 ID. 도메인 DNS를 Route 53에서 관리할 때만"
  type        = string
  default     = null
}
