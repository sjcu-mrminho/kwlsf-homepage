# 백오피스 데이터베이스: RDS PostgreSQL (DB 서브넷, 인터넷 경로 없음).
# - 관리자 비밀번호는 RDS가 Secrets Manager에 만들고 직접 관리해요(코드와 상태 파일에 남지 않아요).
# - 저장 데이터 암호화, 접속은 SSL만 허용, 자동 백업, 삭제 보호.
# - multi_az = true 면 다른 가용 영역에 대기 DB를 두고, 장애 때 1~2분 안에 자동으로 넘어가요.
# 들어오는 연결 허용(앱 작업 보안 그룹 -> 5432)은 바깥(envs)에서 붙여요.

variable "name" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "engine_version" {
  description = "PostgreSQL 주 버전"
  type        = string
  default     = "17"
}
variable "instance_class" {
  type    = string
  default = "db.t4g.micro"
}
variable "multi_az" {
  type    = bool
  default = true
}
variable "allocated_storage_gb" {
  type    = number
  default = 20
}
variable "max_allocated_storage_gb" {
  description = "용량이 모자라면 여기까지 자동으로 늘려요"
  type        = number
  default     = 100
}
variable "db_name" {
  type    = string
  default = "kwlsf"
}
variable "username" {
  type    = string
  default = "kwlsf_admin"
}
variable "backup_retention_days" {
  type    = number
  default = 7
}
variable "deletion_protection" {
  type    = bool
  default = true
}

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
}

resource "aws_security_group" "db" {
  name        = "${var.name}-db"
  description = "App tasks to PostgreSQL"
  vpc_id      = var.vpc_id
}

resource "aws_db_parameter_group" "this" {
  name   = "${var.name}-pg${var.engine_version}"
  family = "postgres${var.engine_version}"

  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }

  parameter {
    name  = "log_min_duration_statement"
    value = "1000" # 1초 넘게 걸린 쿼리를 로그에 남겨요
  }

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_db_instance" "this" {
  identifier     = var.name
  engine         = "postgres"
  engine_version = var.engine_version
  instance_class = var.instance_class

  db_name                     = var.db_name
  username                    = var.username
  manage_master_user_password = true

  allocated_storage     = var.allocated_storage_gb
  max_allocated_storage = var.max_allocated_storage_gb
  storage_type          = "gp3"
  storage_encrypted     = true

  multi_az               = var.multi_az
  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false
  parameter_group_name   = aws_db_parameter_group.this.name

  backup_retention_period   = var.backup_retention_days
  backup_window             = "17:00-17:30"         # 한국 시간 새벽 2시
  maintenance_window        = "sun:18:00-sun:19:00" # 한국 시간 월요일 새벽 3시
  copy_tags_to_snapshot     = true
  deletion_protection       = var.deletion_protection
  skip_final_snapshot       = false
  final_snapshot_identifier = "${var.name}-final"

  auto_minor_version_upgrade      = true
  allow_major_version_upgrade     = false
  apply_immediately               = false
  enabled_cloudwatch_logs_exports = ["postgresql"]
}

output "security_group_id" { value = aws_security_group.db.id }
output "address" { value = aws_db_instance.this.address }
output "port" { value = aws_db_instance.this.port }
output "db_name" { value = aws_db_instance.this.db_name }
output "master_user_secret_arn" { value = aws_db_instance.this.master_user_secret[0].secret_arn }
