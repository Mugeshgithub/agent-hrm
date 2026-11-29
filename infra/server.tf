# The one server: API, web app, HTTPS, the daily jobs and the nightly law sync, in Docker (deploy/).
data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/arm64/hvm/ebs-gp3/ami-id"
}

resource "aws_ecr_repository" "image" {
  for_each             = toset(["hrm-api", "hrm-web"])
  name                 = each.key
  image_tag_mutability = "IMMUTABLE"
  force_delete         = var.shutdown
  image_scanning_configuration { scan_on_push = true }
}

resource "aws_ecr_lifecycle_policy" "image" {
  for_each   = aws_ecr_repository.image
  repository = each.value.name
  policy = jsonencode({ rules = [{
    rulePriority = 1
    description  = "keep the last 4"
    selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 4 }
    action       = { type = "expire" }
  }] })
}

# the keys the owner types in by hand (docs/aws.md): Terraform makes the empty entry and never reads or writes its value
resource "aws_secretsmanager_secret" "app" {
  name                    = "hrm/app"
  recovery_window_in_days = var.shutdown ? 0 : 7 # 0: the name is free at once, for the rebuild
}

resource "aws_instance" "server" {
  ami                    = data.aws_ssm_parameter.ubuntu.value
  instance_type          = "t4g.small"
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.server.id]
  iam_instance_profile   = aws_iam_instance_profile.server.name
  root_block_device {
    volume_type = "gp3"
    volume_size = 20
    encrypted   = true
  }
  metadata_options {
    http_tokens                 = "required" # IMDSv2
    http_put_response_hop_limit = 2          # the containers use the server's role
  }
  credit_specification { cpu_credits = "standard" } # never a surprise bill for CPU
  user_data = templatefile("${path.module}/server.sh.tftpl", {
    domain    = var.domain
    registry  = "${data.aws_caller_identity.me.account_id}.dkr.ecr.eu-north-1.amazonaws.com"
    bucket    = aws_s3_bucket.files.id
    secret    = aws_secretsmanager_secret.app.name
    parameter = aws_ssm_parameter.db_url.name
    deploy    = file("${path.module}/../deploy/hrm-deploy")
  })
  tags = { Name = "hrm" }
  lifecycle { ignore_changes = [ami, user_data] } # a newer Ubuntu must not replace the running server
}

resource "aws_eip" "server" {
  instance = aws_instance.server.id
}
