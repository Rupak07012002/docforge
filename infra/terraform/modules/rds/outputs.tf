output "endpoint" {
  value = module.rds.db_instance_endpoint
}

output "address" {
  value = module.rds.db_instance_address
}

output "port" {
  value = module.rds.db_instance_port
}

output "database_name" {
  value = module.rds.db_instance_name
}

output "master_username" {
  value = module.rds.db_instance_username
}

output "master_user_secret_arn" {
  description = "Secrets Manager ARN holding the RDS-managed master password, for External Secrets to reference."
  value       = module.rds.db_instance_master_user_secret_arn
}

output "security_group_id" {
  value = aws_security_group.rds.id
}
