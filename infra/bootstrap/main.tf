# Run once, first: the bucket that keeps Terraform's own state (what exists on AWS). Nothing secret is in that state: the database password is
# write-only (main config) and the other secrets are typed in by hand.
terraform {
  required_version = ">= 1.11"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

variable "account_id" { type = string }

provider "aws" {
  region              = "eu-north-1"
  allowed_account_ids = [var.account_id]
}

data "aws_caller_identity" "me" {}

resource "aws_s3_bucket" "state" {
  bucket = "hrm-terraform-${data.aws_caller_identity.me.account_id}"
  lifecycle { prevent_destroy = true } # and no force_destroy: AWS refuses to delete it while it holds anything
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

output "state_bucket" {
  value = aws_s3_bucket.state.id
}
