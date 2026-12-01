# The private files (file_store.py): CVs, contracts, documents. Never public, encrypted, HTTPS only.
# Versioning is the undo for a file deleted by mistake. Deleted data normally leaves backups within about 7 days: S3 marks an old version 6 days after
# the deletion, rounded up to the next midnight UTC, and removes it in the background, sometimes a little later; the database's backups are kept 7 days at most (backup_days).
resource "aws_s3_bucket" "files" {
  bucket        = "hrm-files-${data.aws_caller_identity.me.account_id}"
  force_destroy = var.shutdown # otherwise a bucket with a file in it cannot be deleted
}

resource "aws_s3_bucket_public_access_block" "files" {
  bucket                  = aws_s3_bucket.files.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_ownership_controls" "files" {
  bucket = aws_s3_bucket.files.id
  rule { object_ownership = "BucketOwnerEnforced" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "files" {
  bucket = aws_s3_bucket.files.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

resource "aws_s3_bucket_versioning" "files" {
  bucket = aws_s3_bucket.files.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_lifecycle_configuration" "files" {
  depends_on = [aws_s3_bucket_versioning.files]
  bucket     = aws_s3_bucket.files.id
  rule {
    id     = "deleted files leave for good"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration { noncurrent_days = 6 }
    abort_incomplete_multipart_upload { days_after_initiation = 1 }
    expiration { expired_object_delete_marker = true }
  }
}

resource "aws_s3_bucket_policy" "files" {
  depends_on = [aws_s3_bucket_public_access_block.files]
  bucket     = aws_s3_bucket.files.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "HttpsOnly"
      Effect    = "Deny"
      Principal = "*"
      Action    = "s3:*"
      Resource  = [aws_s3_bucket.files.arn, "${aws_s3_bucket.files.arn}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
}
