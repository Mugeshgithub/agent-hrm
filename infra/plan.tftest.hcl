# terraform test, without AWS: what must stay true of the plan.
mock_provider "aws" {
  mock_data "aws_caller_identity" { defaults = { account_id = "123456789012" } }
  mock_data "aws_availability_zones" { defaults = { names = ["eu-north-1a", "eu-north-1b"] } }
  mock_data "aws_iam_policy_document" { defaults = { json = "{}" } }
}

variables {
  account_id  = "123456789012"
  alert_email = "someone@example.com"
}

run "the_rules_that_must_not_change" {
  command = plan

  assert {
    condition     = !aws_db_instance.hrm.publicly_accessible && aws_db_instance.hrm.storage_encrypted && aws_db_instance.hrm.deletion_protection && !aws_db_instance.hrm.multi_az
    error_message = "The database is private, encrypted, protected and one copy."
  }
  assert {
    condition     = aws_db_instance.hrm.backup_retention_period == 1 && one(aws_s3_bucket_lifecycle_configuration.files.rule[0].noncurrent_version_expiration).noncurrent_days == 6
    error_message = "Free plan: 1 day of database backups. Deleted data leaves backups within 7 days (S3 rounds up to the next midnight, so 6)."
  }
  assert {
    condition     = one(aws_s3_bucket_versioning.files.versioning_configuration).status == "Enabled"
    error_message = "Version history is on."
  }
  assert {
    condition     = aws_s3_bucket_public_access_block.files.block_public_acls && aws_s3_bucket_public_access_block.files.block_public_policy && aws_s3_bucket_public_access_block.files.ignore_public_acls && aws_s3_bucket_public_access_block.files.restrict_public_buckets
    error_message = "The files are never public."
  }
  assert {
    condition     = toset([for r in aws_security_group.server.ingress : r.from_port]) == toset([80, 443]) && alltrue([for r in aws_security_group.db.ingress : length(coalesce(r.cidr_blocks, [])) == 0])
    error_message = "The server answers on 80 and 443 only; the database answers no address."
  }
  assert {
    condition     = aws_instance.server.instance_type == "t4g.small" && aws_db_instance.hrm.instance_class == "db.t4g.micro" && aws_instance.server.metadata_options[0].http_tokens == "required"
    error_message = "The sizes in the agreed price; metadata needs a token."
  }
  assert {
    condition     = toset([for n in aws_budgets_budget.month.notification : n.threshold]) == toset([50, 80, 100])
    error_message = "Alerts at 50, 80 and 100%."
  }
  assert {
    condition     = !aws_db_instance.hrm.skip_final_snapshot && !aws_s3_bucket.files.force_destroy && aws_secretsmanager_secret.app.recovery_window_in_days == 7 && alltrue([for r in aws_ecr_repository.image : !r.force_delete])
    error_message = "Nothing that holds data can be deleted by accident."
  }
  assert {
    condition     = aws_sesv2_email_identity.domain.email_identity == "hr.cognivexai.eu" && aws_sesv2_email_identity.hr.email_identity == "hr@cognivexai.eu"
    error_message = "The app writes as its own domain, not the company's, and may only write to the HR address."
  }
}

run "a_shutdown_leaves_nothing_behind" {
  command = plan
  variables { shutdown = true }
  assert {
    condition     = !aws_db_instance.hrm.deletion_protection && aws_db_instance.hrm.skip_final_snapshot && aws_s3_bucket.files.force_destroy && aws_secretsmanager_secret.app.recovery_window_in_days == 0 && alltrue([for r in aws_ecr_repository.image : r.force_delete])
    error_message = "Everything can be deleted, and the secret's name is free for the rebuild."
  }
}

run "eight_days_of_backups_are_refused" {
  command = plan
  variables { backup_days = 8 }
  expect_failures = [var.backup_days]
}
