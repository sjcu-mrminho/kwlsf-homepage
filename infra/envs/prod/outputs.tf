output "site_url" {
  value = local.use_domain ? "https://${var.domain_name}" : "http://${module.alb.dns_name}"
}

output "alb_dns_name" {
  description = "도메인 DNS를 Route 53 밖에서 관리하면 이 주소로 CNAME을 걸어요"
  value       = module.alb.dns_name
}

output "ecr_web_repository_url" {
  value = module.ecr_web.repository_url
}

output "ecr_app_repository_url" {
  value = module.ecr_app.repository_url
}

output "ecs_cluster" {
  value = aws_ecs_cluster.this.name
}

output "db_endpoint" {
  value = "${module.db.address}:${module.db.port}"
}

output "db_master_secret_arn" {
  value = module.db.master_user_secret_arn
}

output "uploads_bucket" {
  value = module.uploads.bucket
}

output "nat_public_ips" {
  description = "앱이 밖으로 나갈 때 쓰는 IP (외부 기관이 IP 허용 목록을 요구하면 이 값을 알려줘요)"
  value       = module.network.nat_public_ips
}

# GitHub 저장소 Settings > Secrets and variables > Actions > Variables 에 AWS_DEPLOY_ROLE_ARN 으로 넣어요.
output "github_deploy_role_arn" {
  value = module.github_oidc.role_arn
}
