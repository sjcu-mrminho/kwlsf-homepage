# 한국수상레저안전연합회 홈페이지 운영 환경 (서울 리전).
# 공개 홈페이지(web)와 백오피스/API(app), DB, 첨부파일 저장소까지 실제 사용자가 쓰는 구성이에요.
#
#   인터넷 -> WAF -> ALB(공개 서브넷) -> web / app 작업(앱 서브넷, 공인 IP 없음) -> RDS(DB 서브넷)
#                                                  \-> NAT -> 인터넷 (이미지, 로그, 외부 API)
#                                                  \-> S3 게이트웨이 엔드포인트 -> ECR 레이어, 첨부파일 버킷

data "aws_caller_identity" "this" {}

locals {
  use_domain = var.domain_name != null && var.route53_zone_id != null
}

module "network" {
  source     = "../../modules/network"
  name       = var.name
  region     = var.region
  nat_per_az = var.nat_per_az
}

module "ecr_web" {
  source = "../../modules/ecr"
  name   = "${var.name}-web"
}

module "ecr_app" {
  source = "../../modules/ecr"
  name   = "${var.name}-app"
}

# ---- HTTPS 인증서 (도메인을 정한 뒤에만 만들어져요) ----
resource "aws_acm_certificate" "site" {
  count                     = local.use_domain ? 1 : 0
  domain_name               = var.domain_name
  subject_alternative_names = var.extra_domain_names
  validation_method         = "DNS"

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_route53_record" "cert_validation" {
  for_each = local.use_domain ? {
    for o in aws_acm_certificate.site[0].domain_validation_options : o.domain_name => o
  } : {}

  zone_id         = var.route53_zone_id
  name            = each.value.resource_record_name
  type            = each.value.resource_record_type
  records         = [each.value.resource_record_value]
  ttl             = 300
  allow_overwrite = true
}

resource "aws_acm_certificate_validation" "site" {
  count                   = local.use_domain ? 1 : 0
  certificate_arn         = aws_acm_certificate.site[0].arn
  validation_record_fqdns = [for r in aws_route53_record.cert_validation : r.fqdn]
}

module "alb" {
  source                = "../../modules/alb"
  name                  = var.name
  vpc_id                = module.network.vpc_id
  subnet_ids            = module.network.public_subnet_ids
  certificate_arn       = local.use_domain ? aws_acm_certificate_validation.site[0].certificate_arn : null
  app_port              = var.app_port
  app_health_check_path = var.app_health_check_path
  admin_allowed_cidrs   = var.admin_allowed_cidrs
  deletion_protection   = var.deletion_protection
}

resource "aws_route53_record" "site" {
  for_each = local.use_domain ? toset(concat([var.domain_name], var.extra_domain_names)) : toset([])
  zone_id  = var.route53_zone_id
  name     = each.value
  type     = "A"

  alias {
    name                   = module.alb.dns_name
    zone_id                = module.alb.zone_id
    evaluate_target_health = true
  }
}

module "waf" {
  count   = var.enable_waf ? 1 : 0
  source  = "../../modules/waf"
  name    = var.name
  alb_arn = module.alb.arn
}

# ---- 데이터 ----
module "db" {
  source               = "../../modules/rds"
  name                 = var.name
  vpc_id               = module.network.vpc_id
  subnet_ids           = module.network.db_subnet_ids
  instance_class       = var.db_instance_class
  multi_az             = var.db_multi_az
  allocated_storage_gb = var.db_storage_gb
  deletion_protection  = var.deletion_protection
}

# app 작업만 DB에 접속할 수 있어요 (web 작업은 못 해요)
resource "aws_vpc_security_group_ingress_rule" "db_from_app" {
  security_group_id            = module.db.security_group_id
  referenced_security_group_id = module.app.security_group_id
  from_port                    = module.db.port
  to_port                      = module.db.port
  ip_protocol                  = "tcp"
}

module "uploads" {
  source      = "../../modules/storage"
  bucket_name = "${var.name}-uploads-${data.aws_caller_identity.this.account_id}"
}

# 앱이 쓰는 비밀 값 (로그인 세션 서명 키). 값은 AWS가 만들어 넣고 상태 파일에 남지 않아요.
resource "aws_secretsmanager_secret" "app" {
  name                    = "${var.name}/app"
  description             = "Back office app secrets"
  recovery_window_in_days = 7
}

ephemeral "aws_secretsmanager_random_password" "session_key" {
  password_length     = 64
  exclude_punctuation = true
}

resource "aws_secretsmanager_secret_version" "app" {
  secret_id                = aws_secretsmanager_secret.app.id
  secret_string_wo         = jsonencode({ SESSION_SECRET = ephemeral.aws_secretsmanager_random_password.session_key.random_password })
  secret_string_wo_version = var.app_secret_version
}

# ---- 컨테이너 ----
resource "aws_ecs_cluster" "this" {
  name = var.name

  setting {
    name  = "containerInsights"
    value = var.container_insights ? "enabled" : "disabled"
  }
}

resource "aws_ecs_cluster_capacity_providers" "this" {
  cluster_name       = aws_ecs_cluster.this.name
  capacity_providers = ["FARGATE"]
}

# 공개 홈페이지 (nginx, 이 저장소 최상위 Dockerfile)
module "web" {
  source                   = "../../modules/ecs_service"
  name                     = var.name
  service                  = "web"
  region                   = var.region
  cluster_arn              = aws_ecs_cluster.this.arn
  vpc_id                   = module.network.vpc_id
  subnet_ids               = module.network.app_subnet_ids
  alb_security_group_id    = module.alb.security_group_id
  target_group_arn         = module.alb.web_target_group_arn
  image                    = "${module.ecr_web.repository_url}:${var.image_tag}"
  cpu                      = var.web_cpu
  memory                   = var.web_memory
  desired_count            = var.web_desired_count
  max_count                = var.web_max_count
  container_health_command = ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1"]

  depends_on = [aws_ecs_cluster_capacity_providers.this]
}

# 백오피스와 API (app/Dockerfile). 관리자 화면, 공지/게시판 관리, 신청 접수.
module "app" {
  source                     = "../../modules/ecs_service"
  name                       = var.name
  service                    = "app"
  region                     = var.region
  cluster_arn                = aws_ecs_cluster.this.arn
  vpc_id                     = module.network.vpc_id
  subnet_ids                 = module.network.app_subnet_ids
  alb_security_group_id      = module.alb.security_group_id
  target_group_arn           = module.alb.app_target_group_arn
  image                      = "${module.ecr_app.repository_url}:${var.image_tag}"
  container_port             = var.app_port
  cpu                        = var.app_cpu
  memory                     = var.app_memory
  desired_count              = var.app_desired_count
  max_count                  = var.app_max_count
  health_check_grace_seconds = 60

  environment = {
    APP_ENV         = "production"
    DB_HOST         = module.db.address
    DB_PORT         = tostring(module.db.port)
    DB_NAME         = module.db.db_name
    DB_SSLMODE      = "require"
    UPLOAD_BUCKET   = module.uploads.bucket
    AWS_REGION      = var.region
    PUBLIC_BASE_URL = local.use_domain ? "https://${var.domain_name}" : "http://${module.alb.dns_name}"
  }

  secrets = {
    DB_USER        = "${module.db.master_user_secret_arn}:username::"
    DB_PASSWORD    = "${module.db.master_user_secret_arn}:password::"
    SESSION_SECRET = "${aws_secretsmanager_secret.app.arn}:SESSION_SECRET::"
  }
  secret_arns      = [module.db.master_user_secret_arn, aws_secretsmanager_secret.app.arn]
  task_policy_json = module.uploads.app_access_policy_json

  depends_on = [aws_ecs_cluster_capacity_providers.this, aws_secretsmanager_secret_version.app]
}

module "github_oidc" {
  source               = "../../modules/github_oidc"
  name                 = var.name
  github_repository    = var.github_repository
  create_oidc_provider = var.create_github_oidc_provider
  ecr_repository_arns  = [module.ecr_web.repository_arn, module.ecr_app.repository_arn]
  ecs_service_arns     = [module.web.service_arn, module.app.service_arn]
  pass_role_arns = [
    module.web.execution_role_arn, module.web.task_role_arn,
    module.app.execution_role_arn, module.app.task_role_arn,
  ]
}

# ---- 월 비용 알림 (예산 알림 2개까지는 무료) ----
resource "aws_budgets_budget" "monthly" {
  count        = var.budget_alert_email != null ? 1 : 0
  name         = "${var.name}-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.budget_alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.budget_alert_email]
  }
}
