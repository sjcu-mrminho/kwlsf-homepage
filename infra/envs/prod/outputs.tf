output "site_url" {
  value = local.use_domain ? "https://${var.domain_name}" : "http://${module.alb.dns_name}"
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "ecs_cluster" {
  value = module.ecs.cluster_name
}

output "ecs_service" {
  value = module.ecs.service_name
}

output "ecs_task_family" {
  value = module.ecs.task_family
}

# GitHub 저장소 Settings > Secrets and variables > Actions > Variables 에 AWS_DEPLOY_ROLE_ARN 으로 넣어요.
output "github_deploy_role_arn" {
  value = module.github_oidc.role_arn
}
