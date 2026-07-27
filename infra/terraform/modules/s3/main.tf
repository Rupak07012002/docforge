# S3 bucket replacing MinIO (used in local docker-compose) as Langfuse's
# blob storage for event/media uploads in production. The Terraform state
# backend bucket is deliberately NOT provisioned here - it's a bootstrap
# step that has to exist before this config can run (see
# infra/terraform/environments/prod/README.md).

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "langfuse" {
  bucket = "${var.name}-langfuse-${data.aws_caller_identity.current.account_id}"
  tags   = var.tags
}

resource "aws_s3_bucket_versioning" "langfuse" {
  bucket = aws_s3_bucket.langfuse.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "langfuse" {
  bucket = aws_s3_bucket.langfuse.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "langfuse" {
  bucket                  = aws_s3_bucket.langfuse.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "langfuse" {
  bucket = aws_s3_bucket.langfuse.id
  rule {
    id     = "expire-old-versions"
    status = "Enabled"
    noncurrent_version_expiration {
      noncurrent_days = 90
    }
    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }
}

# IRSA role for the Langfuse Helm release's service account to read/write
# this bucket, without static AWS keys.
module "langfuse_s3_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.48"

  role_name = "${var.name}-langfuse-s3"

  role_policy_arns = {
    langfuse_s3 = aws_iam_policy.langfuse_s3.arn
  }

  oidc_providers = {
    main = {
      provider_arn               = var.oidc_provider_arn
      namespace_service_accounts = ["docforge:langfuse"]
    }
  }

  tags = var.tags
}

resource "aws_iam_policy" "langfuse_s3" {
  name        = "${var.name}-langfuse-s3"
  description = "Langfuse access to its S3 event/media bucket"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ListBucket"
        Effect = "Allow"
        Action = ["s3:ListBucket"]
        Resource = [aws_s3_bucket.langfuse.arn]
      },
      {
        Sid    = "ReadWriteObjects"
        Effect = "Allow"
        Action = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
        Resource = ["${aws_s3_bucket.langfuse.arn}/*"]
      }
    ]
  })
}
