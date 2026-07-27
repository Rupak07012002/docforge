# Provisions the AWS-side half of External Secrets Operator: the
# Secrets Manager container(s) and an IRSA role scoped to read-only
# access on docforge/* secrets. The k8s-side half (installing ESO itself
# and its ClusterSecretStore CRD referencing this role) lives in gitops/ -
# Terraform manages AWS resources, Argo CD manages what's inside the
# cluster.

resource "aws_secretsmanager_secret" "api" {
  name        = "docforge/api"
  description = "Shared credentials for docforge-api and docforge-worker (DATABASE_URL, REDIS_URL, CELERY_*, GITHUB_*, LITELLM_API_KEY, LANGFUSE_*)."
  kms_key_id  = var.kms_key_arn
  tags        = var.tags
}

# Placeholder version so the secret has *something* for ExternalSecret to
# sync before real values are populated out-of-band (`aws secretsmanager
# put-secret-value` or the console) - `ignore_changes` keeps `terraform
# apply` from ever clobbering the real values with this placeholder again
# once they're set.
resource "aws_secretsmanager_secret_version" "api_placeholder" {
  secret_id = aws_secretsmanager_secret.api.id
  secret_string = jsonencode({
    DATABASE_URL          = "REPLACE_ME"
    REDIS_URL              = "REPLACE_ME"
    CELERY_BROKER_URL       = "REPLACE_ME"
    CELERY_RESULT_BACKEND    = "REPLACE_ME"
    GITHUB_TOKEN              = "REPLACE_ME"
    GITHUB_WEBHOOK_SECRET      = "REPLACE_ME"
    LINEAR_WEBHOOK_SECRET       = "REPLACE_ME"
    LITELLM_API_KEY               = "REPLACE_ME"
    LANGFUSE_PUBLIC_KEY             = "REPLACE_ME"
    LANGFUSE_SECRET_KEY               = "REPLACE_ME"
  })

  lifecycle {
    ignore_changes = [secret_string]
  }
}

module "external_secrets_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.48"

  role_name = "${var.name}-external-secrets"

  role_policy_arns = {
    secrets_read = aws_iam_policy.external_secrets_read.arn
  }

  oidc_providers = {
    main = {
      provider_arn               = var.oidc_provider_arn
      namespace_service_accounts = ["external-secrets:external-secrets"]
    }
  }

  tags = var.tags
}

resource "aws_iam_policy" "external_secrets_read" {
  name        = "${var.name}-external-secrets-read"
  description = "Read-only access to docforge/* secrets in Secrets Manager"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "ReadDocforgeSecrets"
        Effect   = "Allow"
        Action   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
        Resource = ["arn:aws:secretsmanager:*:*:secret:docforge/*"]
      },
      {
        Sid      = "ListSecrets"
        Effect   = "Allow"
        Action   = ["secretsmanager:ListSecrets"]
        Resource = ["*"]
      }
    ]
  })
}
