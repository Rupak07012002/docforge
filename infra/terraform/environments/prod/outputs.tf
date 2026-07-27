output "cluster_name" {
  value = module.eks.cluster_name
}

output "cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "configure_kubectl" {
  value = "aws eks update-kubeconfig --region ${var.aws_region} --name ${module.eks.cluster_name}"
}

output "vpc_id" {
  value = module.vpc.vpc_id
}

output "rds_endpoint" {
  value = module.rds.endpoint
}

output "rds_master_user_secret_arn" {
  value = module.rds.master_user_secret_arn
}

output "redis_primary_endpoint" {
  value = module.elasticache.primary_endpoint_address
}

output "langfuse_s3_bucket" {
  value = module.s3.bucket_name
}

output "langfuse_s3_irsa_role_arn" {
  value = module.s3.langfuse_irsa_role_arn
}

output "external_secrets_irsa_role_arn" {
  value = module.external_secrets.irsa_role_arn
}

output "docforge_api_secret_name" {
  value = module.external_secrets.api_secret_name
}

output "aws_lb_controller_irsa_role_arn" {
  value = module.eks.aws_lb_controller_role_arn
}

output "kms_key_arn" {
  value = module.kms.key_arn
}
