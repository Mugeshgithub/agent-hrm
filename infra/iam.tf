# What the server may do, and nothing else. No keys: the role is the server's.
data "aws_iam_policy_document" "server" {
  statement {
    sid       = "Files"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"] # not DeleteObjectVersion: the app cannot remove the undo
    resources = ["${aws_s3_bucket.files.arn}/files/*"]
  }
  statement {
    sid       = "MissingIsMissing" # without it S3 answers "denied" for a file that does not exist
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.files.arn]
  }
  statement {
    sid       = "Secrets"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.app.arn]
  }
  statement {
    sid       = "DatabaseAddress"
    actions   = ["ssm:GetParameter"]
    resources = [aws_ssm_parameter.db_url.arn]
  }
  statement {
    sid       = "ImagesLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    sid       = "Images"
    actions   = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer", "ecr:BatchCheckLayerAvailability"]
    resources = [for r in aws_ecr_repository.image : r.arn]
  }
  statement {
    sid       = "Email"
    actions   = ["ses:SendEmail"]
    resources = [aws_sesv2_email_identity.domain.arn, aws_sesv2_email_identity.hr.arn] # hr: where bounces go, and the test address
    condition {
      test     = "StringEquals"
      variable = "ses:FromAddress"
      values   = ["no-reply@${var.domain}"]
    }
  }
}

resource "aws_iam_role" "server" {
  name = "hrm-server"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ec2.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy" "server" {
  role   = aws_iam_role.server.id
  policy = data.aws_iam_policy_document.server.json
}

# Session Manager and Run Command (deploys): the actions of AmazonSSMManagedInstanceCore without its access to every parameter of the account
resource "aws_iam_role_policy" "session_manager" {
  role = aws_iam_role.server.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Action = ["ssm:UpdateInstanceInformation", "ssm:ListAssociations", "ssm:ListInstanceAssociations", "ssm:DescribeAssociation",
        "ssm:GetDeployablePatchSnapshotForInstance", "ssm:GetDocument", "ssm:DescribeDocument", "ssm:GetManifest", "ssm:PutInventory",
        "ssm:PutComplianceItems", "ssm:PutConfigurePackageResult", "ssm:UpdateAssociationStatus", "ssm:UpdateInstanceAssociationStatus",
        "ssmmessages:CreateControlChannel", "ssmmessages:CreateDataChannel", "ssmmessages:OpenControlChannel", "ssmmessages:OpenDataChannel",
        "ec2messages:AcknowledgeMessage", "ec2messages:DeleteMessage", "ec2messages:FailMessage", "ec2messages:GetEndpoint",
      "ec2messages:GetMessages", "ec2messages:SendReply"]
      Resource = "*"
    }]
  })
}

resource "aws_iam_instance_profile" "server" {
  name = "hrm-server"
  role = aws_iam_role.server.name
}
