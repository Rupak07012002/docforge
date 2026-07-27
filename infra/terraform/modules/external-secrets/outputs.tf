output "api_secret_arn" {
  value = aws_secretsmanager_secret.api.arn
}

output "api_secret_name" {
  value = aws_secretsmanager_secret.api.name
}

output "irsa_role_arn" {
  value = module.external_secrets_irsa.iam_role_arn
}
