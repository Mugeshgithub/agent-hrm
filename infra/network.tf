# A network of its own. The server is in a public subnet and answers on 80 and 443 only; the database is in private subnets with no way out
# and answers to the server only. No NAT gateway and no load balancer (they would be most of the budget). No SSH: Session Manager (iam.tf).
data "aws_availability_zones" "here" { state = "available" }

resource "aws_vpc" "hrm" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_hostnames = true
  tags                 = { Name = "hrm" }
}

resource "aws_internet_gateway" "hrm" {
  vpc_id = aws_vpc.hrm.id
}

resource "aws_subnet" "public" {
  vpc_id            = aws_vpc.hrm.id
  cidr_block        = "10.20.0.0/24"
  availability_zone = data.aws_availability_zones.here.names[0]
  tags              = { Name = "hrm-public" }
}

resource "aws_subnet" "db" { # RDS asks for two zones even for one copy
  count             = 2
  vpc_id            = aws_vpc.hrm.id
  cidr_block        = "10.20.${10 + count.index}.0/24"
  availability_zone = data.aws_availability_zones.here.names[count.index]
  tags              = { Name = "hrm-db-${count.index}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.hrm.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.hrm.id
  }
}

resource "aws_route_table_association" "public" {
  subnet_id      = aws_subnet.public.id
  route_table_id = aws_route_table.public.id
}

resource "aws_vpc_endpoint" "s3" { # free: files reach S3 without the internet
  vpc_id          = aws_vpc.hrm.id
  service_name    = "com.amazonaws.eu-north-1.s3"
  route_table_ids = [aws_route_table.public.id]
}

resource "aws_security_group" "server" {
  name   = "hrm-server"
  vpc_id = aws_vpc.hrm.id
  dynamic "ingress" {
    for_each = [80, 443]
    content {
      from_port   = ingress.value
      to_port     = ingress.value
      protocol    = "tcp"
      cidr_blocks = ["0.0.0.0/0"]
    }
  }
  egress { # Anthropic, OpenAI, Légifrance, AWS, the certificate authority
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "db" {
  name   = "hrm-db"
  vpc_id = aws_vpc.hrm.id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.server.id]
  }
}
