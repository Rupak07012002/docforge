output "bucket_name" {
  value = aws_s3_bucket.langfuse.id
}

output "bucket_arn" {
  value = aws_s3_bucket.langfuse.arn
}

output "langfuse_irsa_role_arn" {
  value = module.langfuse_s3_irsa.iam_role_arn
}
