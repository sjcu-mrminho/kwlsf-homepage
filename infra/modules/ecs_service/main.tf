# Fargate(ARM64) 서비스 하나: 작업 정의, 보안 그룹, 로그, 실행/작업 역할, 자동 확장.
# web(공개 홈페이지)과 app(백오피스와 API)이 이 모듈을 하나씩 써요.
# 작업은 앱 서브넷(비공개)에서 공인 IP 없이 돌아요. 들어오는 연결은 로드밸런서에서만 받아요.
# 배포 때마다 GitHub Actions가 새 작업 정의를 등록하므로, Terraform은 서비스의
# task_definition 변경을 무시해요(서로 되돌리지 않게).

variable "name" {
  description = "앞붙임말 (예: kwlsf)"
  type        = string
}
variable "service" {
  description = "서비스 이름 (예: web, app). 컨테이너 이름도 같아요"
  type        = string
}
variable "region" { type = string }
variable "cluster_arn" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "alb_security_group_id" { type = string }
variable "target_group_arn" { type = string }
variable "image" {
  description = "처음 배포할 이미지 주소 (예: <ECR 주소>:<태그>)"
  type        = string
}
variable "container_port" {
  type    = number
  default = 8080
}
variable "cpu" {
  description = "작업 하나의 vCPU (256 = 0.25 vCPU)"
  type        = number
  default     = 256
}
variable "memory" {
  description = "작업 하나의 메모리(MiB)"
  type        = number
  default     = 512
}
variable "desired_count" {
  description = "평소에 띄워 둘 작업 수. 운영은 2(가용 영역마다 하나)를 권해요"
  type        = number
  default     = 2
}
variable "max_count" {
  description = "CPU가 바쁠 때 늘릴 수 있는 최대 작업 수. desired_count 이하면 자동 확장을 쓰지 않아요"
  type        = number
  default     = 4
}
variable "environment" {
  description = "컨테이너 환경 변수 (비밀이 아닌 값)"
  type        = map(string)
  default     = {}
}
variable "secrets" {
  description = "컨테이너 환경 변수로 넣을 Secrets Manager 값. 이름 => valueFrom(ARN 또는 ARN:json키::)"
  type        = map(string)
  default     = {}
}
variable "secret_arns" {
  description = "위 secrets 가 가리키는 비밀의 ARN 목록 (실행 역할에 읽기 권한을 줘요)"
  type        = list(string)
  default     = []
}
variable "task_policy_json" {
  description = "앱 자신이 AWS를 부를 때 필요한 권한 (없으면 null)"
  type        = string
  default     = null
}
variable "container_health_command" {
  description = "컨테이너 안에서 돌릴 상태 확인 명령. 이미지에 wget/curl이 없으면 null (로드밸런서 상태 확인만 써요)"
  type        = list(string)
  default     = null
}
variable "health_check_grace_seconds" {
  type    = number
  default = 30
}
variable "log_retention_days" {
  type    = number
  default = 30
}

locals {
  full_name = "${var.name}-${var.service}"
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/ecs/${var.name}/${var.service}"
  retention_in_days = var.log_retention_days
}

data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

# ECS가 이미지를 내려받고, 로그를 쓰고, 비밀 값을 꺼내 넣는 데 쓰는 역할
resource "aws_iam_role" "execution" {
  name               = "${local.full_name}-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

data "aws_iam_policy_document" "read_secrets" {
  count = length(var.secret_arns) > 0 ? 1 : 0
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = var.secret_arns
  }
}

resource "aws_iam_role_policy" "read_secrets" {
  count  = length(var.secret_arns) > 0 ? 1 : 0
  name   = "read-secrets"
  role   = aws_iam_role.execution.id
  policy = data.aws_iam_policy_document.read_secrets[0].json
}

# 앱 자신이 AWS를 부를 때 쓰는 역할 (예: 첨부파일 S3)
resource "aws_iam_role" "task" {
  name               = "${local.full_name}-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy" "task" {
  count  = var.task_policy_json != null ? 1 : 0
  name   = "app"
  role   = aws_iam_role.task.id
  policy = var.task_policy_json
}

resource "aws_ecs_task_definition" "this" {
  family                   = local.full_name
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.cpu
  memory                   = var.memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn

  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "ARM64"
  }

  container_definitions = jsonencode([merge(
    {
      name         = var.service
      image        = var.image
      essential    = true
      portMappings = [{ containerPort = var.container_port, protocol = "tcp" }]
      environment  = [for k, v in var.environment : { name = k, value = v }]
      secrets      = [for k, v in var.secrets : { name = k, valueFrom = v }]
      logConfiguration = {
        logDriver = "awslogs"
        options = {
          awslogs-group         = aws_cloudwatch_log_group.this.name
          awslogs-region        = var.region
          awslogs-stream-prefix = var.service
        }
      }
    },
    var.container_health_command == null ? {} : {
      healthCheck = {
        command     = var.container_health_command
        interval    = 30
        timeout     = 5
        retries     = 3
        startPeriod = 15
      }
    }
  )])
}

resource "aws_security_group" "this" {
  name        = local.full_name
  description = "ALB to ${var.service} tasks"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "from_alb" {
  security_group_id            = aws_security_group.this.id
  referenced_security_group_id = var.alb_security_group_id
  from_port                    = var.container_port
  to_port                      = var.container_port
  ip_protocol                  = "tcp"
}

# 밖으로 나가는 연결 (NAT를 거쳐 ECR, CloudWatch, Secrets Manager, 외부 API / 같은 VPC의 DB)
resource "aws_vpc_security_group_egress_rule" "all" {
  security_group_id = aws_security_group.this.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_ecs_service" "this" {
  name            = var.service
  cluster         = var.cluster_arn
  task_definition = aws_ecs_task_definition.this.arn
  desired_count   = var.desired_count

  capacity_provider_strategy {
    capacity_provider = "FARGATE"
    weight            = 1
  }

  network_configuration {
    subnets          = var.subnet_ids
    security_groups  = [aws_security_group.this.id]
    assign_public_ip = false
  }

  load_balancer {
    target_group_arn = var.target_group_arn
    container_name   = var.service
    container_port   = var.container_port
  }

  deployment_minimum_healthy_percent = 100
  deployment_maximum_percent         = 200
  health_check_grace_period_seconds  = var.health_check_grace_seconds

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }
}

# ---- 자동 확장: 평균 CPU 60%를 넘으면 늘리고, 한가하면 줄여요 ----
locals {
  autoscale = var.max_count > var.desired_count
}

resource "aws_appautoscaling_target" "this" {
  count              = local.autoscale ? 1 : 0
  service_namespace  = "ecs"
  resource_id        = "service/${element(split("/", var.cluster_arn), 1)}/${aws_ecs_service.this.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = var.desired_count
  max_capacity       = var.max_count
}

resource "aws_appautoscaling_policy" "cpu" {
  count              = local.autoscale ? 1 : 0
  name               = "${local.full_name}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = aws_appautoscaling_target.this[0].service_namespace
  resource_id        = aws_appautoscaling_target.this[0].resource_id
  scalable_dimension = aws_appautoscaling_target.this[0].scalable_dimension

  target_tracking_scaling_policy_configuration {
    target_value       = 60
    scale_in_cooldown  = 300
    scale_out_cooldown = 60

    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

output "service_name" { value = aws_ecs_service.this.name }
output "service_arn" { value = aws_ecs_service.this.id }
output "task_family" { value = aws_ecs_task_definition.this.family }
output "security_group_id" { value = aws_security_group.this.id }
output "execution_role_arn" { value = aws_iam_role.execution.arn }
output "task_role_arn" { value = aws_iam_role.task.arn }
