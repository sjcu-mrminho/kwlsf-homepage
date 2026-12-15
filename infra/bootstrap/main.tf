# Terraform 상태(state)를 보관할 S3 버킷을 만드는 1회용 설정이에요.
# 이 폴더만 로컬 상태로 한 번 적용하고, 그 다음부터는 envs/prod 가 이 버킷을 써요.
# 잠금은 S3 자체 잠금(use_lockfile)을 쓰므로 DynamoDB 표는 만들지 않아요.

terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "ap-northeast-2"

  default_tags {
    tags = {
      Project   = "kwlsf-homepage"
      ManagedBy = "terraform"
    }
  }
}

variable "state_bucket_name" {
  description = "상태 파일용 S3 버킷 이름 (전 세계에서 하나뿐이어야 해요)"
  type        = string
}

resource "aws_s3_bucket" "state" {
  bucket = var.state_bucket_name

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# 오래된 상태 파일 버전은 90일 뒤 지워 저장 요금이 쌓이지 않게 해요.
resource "aws_s3_bucket_lifecycle_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    id     = "expire-old-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration {
      noncurrent_days = 90
    }
  }
}

output "state_bucket" {
  value = aws_s3_bucket.state.bucket
}
