# 운영용 네트워크: 가용 영역 2곳에 3층 서브넷.
#   공개 서브넷   : 로드밸런서(ALB)와 NAT 게이트웨이만 둬요.
#   앱 서브넷     : ECS Fargate 작업. 공인 IP가 없어 인터넷에서 직접 닿지 않아요.
#                   밖으로 나가는 연결(이미지 받기, 로그, 외부 API)은 NAT를 거쳐요.
#   DB 서브넷     : RDS. 인터넷으로 나가는 길 자체가 없어요.
# S3 게이트웨이 엔드포인트(무료)를 앱 서브넷에 붙여서, ECR 이미지 레이어와 첨부파일
# 전송이 NAT를 거치지 않게 해요(NAT 데이터 요금 절약).

variable "name" { type = string }
variable "region" { type = string }
variable "cidr" {
  type    = string
  default = "10.20.0.0/16"
}
variable "nat_per_az" {
  description = "true면 가용 영역마다 NAT를 하나씩 둬요(한쪽 영역 장애에도 밖으로 나가는 연결 유지, NAT 비용 2배)"
  type        = bool
  default     = false
}

data "aws_availability_zones" "this" {
  state = "available"
}

locals {
  azs     = slice(data.aws_availability_zones.this.names, 0, 2)
  nat_azs = var.nat_per_az ? [0, 1] : [0]
}

resource "aws_vpc" "this" {
  cidr_block           = var.cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = var.name }
}

# 기본 보안 그룹은 아무 것도 허용하지 않게 비워 둬요.
resource "aws_default_security_group" "this" {
  vpc_id = aws_vpc.this.id
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = var.name }
}

# ---- 서브넷 ----
resource "aws_subnet" "public" {
  count                   = 2
  vpc_id                  = aws_vpc.this.id
  availability_zone       = local.azs[count.index]
  cidr_block              = cidrsubnet(var.cidr, 8, count.index) # 10.20.0.0/24, 10.20.1.0/24
  map_public_ip_on_launch = false
  tags                    = { Name = "${var.name}-public-${local.azs[count.index]}", Tier = "public" }
}

resource "aws_subnet" "app" {
  count             = 2
  vpc_id            = aws_vpc.this.id
  availability_zone = local.azs[count.index]
  cidr_block        = cidrsubnet(var.cidr, 8, count.index + 10) # 10.20.10.0/24, 10.20.11.0/24
  tags              = { Name = "${var.name}-app-${local.azs[count.index]}", Tier = "app" }
}

resource "aws_subnet" "db" {
  count             = 2
  vpc_id            = aws_vpc.this.id
  availability_zone = local.azs[count.index]
  cidr_block        = cidrsubnet(var.cidr, 8, count.index + 20) # 10.20.20.0/24, 10.20.21.0/24
  tags              = { Name = "${var.name}-db-${local.azs[count.index]}", Tier = "db" }
}

# ---- 공개 서브넷: 인터넷 게이트웨이로 ----
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-public" }
}

resource "aws_route" "public_internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.this.id
}

resource "aws_route_table_association" "public" {
  count          = 2
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# ---- NAT 게이트웨이 (공개 서브넷에 둬요) ----
resource "aws_eip" "nat" {
  for_each = toset([for i in local.nat_azs : tostring(i)])
  domain   = "vpc"
  tags     = { Name = "${var.name}-nat-${local.azs[tonumber(each.key)]}" }
}

resource "aws_nat_gateway" "this" {
  for_each      = aws_eip.nat
  allocation_id = each.value.id
  subnet_id     = aws_subnet.public[tonumber(each.key)].id
  tags          = { Name = "${var.name}-nat-${local.azs[tonumber(each.key)]}" }

  depends_on = [aws_internet_gateway.this]
}

# ---- 앱 서브넷: 밖으로 나갈 때만 NAT로 ----
resource "aws_route_table" "app" {
  count  = 2
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-app-${local.azs[count.index]}" }
}

resource "aws_route" "app_nat" {
  count                  = 2
  route_table_id         = aws_route_table.app[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.this[var.nat_per_az ? tostring(count.index) : "0"].id
}

resource "aws_route_table_association" "app" {
  count          = 2
  subnet_id      = aws_subnet.app[count.index].id
  route_table_id = aws_route_table.app[count.index].id
}

# ---- DB 서브넷: VPC 안에서만 통해요 (인터넷 경로 없음) ----
resource "aws_route_table" "db" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-db" }
}

resource "aws_route_table_association" "db" {
  count          = 2
  subnet_id      = aws_subnet.db[count.index].id
  route_table_id = aws_route_table.db.id
}

# ---- S3 게이트웨이 엔드포인트 (무료) ----
resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.this.id
  service_name      = "com.amazonaws.${var.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = aws_route_table.app[*].id
  tags              = { Name = "${var.name}-s3" }
}

output "vpc_id" { value = aws_vpc.this.id }
output "vpc_cidr" { value = aws_vpc.this.cidr_block }
output "public_subnet_ids" { value = aws_subnet.public[*].id }
output "app_subnet_ids" { value = aws_subnet.app[*].id }
output "db_subnet_ids" { value = aws_subnet.db[*].id }
output "nat_public_ips" { value = [for e in aws_eip.nat : e.public_ip] }
