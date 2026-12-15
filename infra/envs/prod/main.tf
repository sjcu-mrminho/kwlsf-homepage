locals {
  use_domain = var.domain_name != null && var.route53_zone_id != null
}

module "network" {
  source = "../../modules/network"
  name   = var.name
}

module "ecr" {
  source = "../../modules/ecr"
  name   = "${var.name}-web"
}

# ---- HTTPS 인증서 (도메인을 정한 뒤에만 만들어져요) ----
resource "aws_acm_certificate" "site" {
  count             = local.use_domain ? 1 : 0
  domain_name       = var.domain_name
  validation_method = "DNS"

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
  source          = "../../modules/alb"
  name            = var.name
  vpc_id          = module.network.vpc_id
  subnet_ids      = module.network.public_subnet_ids
  certificate_arn = local.use_domain ? aws_acm_certificate_validation.site[0].certificate_arn : null
}

resource "aws_route53_record" "site" {
  count   = local.use_domain ? 1 : 0
  zone_id = var.route53_zone_id
  name    = var.domain_name
  type    = "A"

  alias {
    name                   = module.alb.dns_name
    zone_id                = module.alb.zone_id
    evaluate_target_health = true
  }
}

module "ecs" {
  source                = "../../modules/ecs_service"
  name                  = var.name
  region                = var.region
  vpc_id                = module.network.vpc_id
  subnet_ids            = module.network.public_subnet_ids
  alb_security_group_id = module.alb.security_group_id
  target_group_arn      = module.alb.target_group_arn
  image                 = "${module.ecr.repository_url}:${var.image_tag}"
  cpu                   = var.web_cpu
  memory                = var.web_memory
  desired_count         = var.web_desired_count
  use_spot              = var.use_fargate_spot
}

module "github_oidc" {
  source               = "../../modules/github_oidc"
  name                 = var.name
  github_repository    = var.github_repository
  create_oidc_provider = var.create_github_oidc_provider
  ecr_repository_arn   = module.ecr.repository_arn
  ecs_cluster_arn      = module.ecs.cluster_arn
  ecs_service_name     = module.ecs.service_name
  pass_role_arns       = [module.ecs.execution_role_arn, module.ecs.task_role_arn]
}

# ---- 백오피스 단계에서 추가할 것 (지금은 만들지 않아요) ----
# - RDS PostgreSQL db.t4g.micro (module.network.private_subnet_ids, 웹/관리자 작업 보안 그룹에서만 접속)
# - DB 비밀번호는 Secrets Manager (manage_master_user_password = true)
# - 관리자/API 컨테이너용 두 번째 ECS 서비스와 대상 그룹, 로드밸런서 경로 규칙 (/admin, /api)
# - 첨부파일용 비공개 S3 버킷과 작업 역할 권한
