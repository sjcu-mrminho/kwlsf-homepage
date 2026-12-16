# 인터넷에서 들어오는 요청을 받는 Application Load Balancer (공개 서브넷).
# 경로에 따라 두 서비스로 나눠 보내요.
#   /api/*, /admin, /admin/*  -> app (백오피스와 API)
#   그 밖의 모든 경로          -> web (공개 홈페이지, nginx)
# certificate_arn 이 있으면 HTTPS(443)로 받고 HTTP(80)는 HTTPS로 넘겨요.
# 실제 운영(로그인이 있는 관리자 화면)은 반드시 인증서를 넣은 상태로 열어요.

variable "name" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "certificate_arn" {
  type    = string
  default = null
}
variable "web_port" {
  type    = number
  default = 8080
}
variable "app_port" {
  type    = number
  default = 8080
}
variable "web_health_check_path" {
  type    = string
  default = "/healthz"
}
variable "app_health_check_path" {
  type    = string
  default = "/healthz"
}
variable "admin_allowed_cidrs" {
  description = "관리자 화면(/admin)을 열 수 있는 IP 대역. 비우면 누구나 로그인 화면까지는 열 수 있어요"
  type        = list(string)
  default     = []

  validation {
    condition     = length(var.admin_allowed_cidrs) <= 3
    error_message = "로드밸런서 규칙 한 개에 넣을 수 있는 값 수 제한 때문에 3개까지만 넣을 수 있어요."
  }
}
variable "deletion_protection" {
  type    = bool
  default = true
}

locals {
  https          = var.certificate_arn != null
  admin_paths    = ["/admin", "/admin/*"]
  restrict_admin = length(var.admin_allowed_cidrs) > 0
}

resource "aws_security_group" "alb" {
  name        = "${var.name}-alb"
  description = "Internet to ALB"
  vpc_id      = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "http" {
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 80
  to_port           = 80
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_ingress_rule" "https" {
  count             = local.https ? 1 : 0
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "all" {
  security_group_id = aws_security_group.alb.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "-1"
}

resource "aws_lb" "this" {
  name                       = var.name
  load_balancer_type         = "application"
  internal                   = false
  security_groups            = [aws_security_group.alb.id]
  subnets                    = var.subnet_ids
  idle_timeout               = 60
  drop_invalid_header_fields = true
  enable_deletion_protection = var.deletion_protection
}

resource "aws_lb_target_group" "web" {
  name                 = "${var.name}-web"
  port                 = var.web_port
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = var.vpc_id
  deregistration_delay = 30

  health_check {
    path                = var.web_health_check_path
    matcher             = "200"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_target_group" "app" {
  name                 = "${var.name}-app"
  port                 = var.app_port
  protocol             = "HTTP"
  target_type          = "ip"
  vpc_id               = var.vpc_id
  deregistration_delay = 30

  health_check {
    path                = var.app_health_check_path
    matcher             = "200"
    interval            = 30
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.this.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = local.https ? "redirect" : "forward"
    target_group_arn = local.https ? null : aws_lb_target_group.web.arn

    dynamic "redirect" {
      for_each = local.https ? [1] : []
      content {
        port        = "443"
        protocol    = "HTTPS"
        status_code = "HTTP_301"
      }
    }
  }
}

resource "aws_lb_listener" "https" {
  count             = local.https ? 1 : 0
  load_balancer_arn = aws_lb.this.arn
  port              = 443
  protocol          = "HTTPS"
  ssl_policy        = "ELBSecurityPolicy-TLS13-1-2-2021-06"
  certificate_arn   = var.certificate_arn

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.web.arn
  }
}

locals {
  main_listener_arn = local.https ? aws_lb_listener.https[0].arn : aws_lb_listener.http.arn
}

# /api/* -> app
resource "aws_lb_listener_rule" "api" {
  listener_arn = local.main_listener_arn
  priority     = 10

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }

  condition {
    path_pattern { values = ["/api/*"] }
  }
}

# /admin -> app (허용 IP가 있으면 그 IP에서 온 요청만)
resource "aws_lb_listener_rule" "admin" {
  listener_arn = local.main_listener_arn
  priority     = 20

  action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }

  condition {
    path_pattern { values = local.admin_paths }
  }

  dynamic "condition" {
    for_each = local.restrict_admin ? [1] : []
    content {
      source_ip { values = var.admin_allowed_cidrs }
    }
  }
}

# 허용 IP가 아닌 곳에서 온 /admin 요청은 403
resource "aws_lb_listener_rule" "admin_deny" {
  count        = local.restrict_admin ? 1 : 0
  listener_arn = local.main_listener_arn
  priority     = 21

  action {
    type = "fixed-response"
    fixed_response {
      content_type = "text/plain"
      message_body = "Forbidden"
      status_code  = "403"
    }
  }

  condition {
    path_pattern { values = local.admin_paths }
  }
}

output "arn" { value = aws_lb.this.arn }
output "security_group_id" { value = aws_security_group.alb.id }
output "web_target_group_arn" { value = aws_lb_target_group.web.arn }
output "app_target_group_arn" { value = aws_lb_target_group.app.arn }
output "dns_name" { value = aws_lb.this.dns_name }
output "zone_id" { value = aws_lb.this.zone_id }
output "listener_arn" { value = local.main_listener_arn }
