terraform {
  required_version = ">= 1.10"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }

  # 상태 파일은 bootstrap 에서 만든 S3 버킷에 둬요.
  # 버킷 이름은 저장소에 올리지 않도록 backend.hcl 에 적고
  #   terraform init -backend-config=backend.hcl
  # 로 초기화해요. (backend.hcl.example 참고)
  backend "s3" {
    key          = "kwlsf-homepage/prod/terraform.tfstate"
    region       = "ap-northeast-2"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region

  default_tags {
    tags = {
      Project     = "kwlsf-homepage"
      Environment = "prod"
      ManagedBy   = "terraform"
    }
  }
}
