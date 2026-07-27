# Wraps the community terraform-aws-modules/rds module. Postgres 17 on RDS
# supports the pgvector extension natively (RDS has supported pgvector
# since Postgres 15.2) - `CREATE EXTENSION vector` is run by
# services/api's own Alembic migration 0001, not by Terraform.

resource "aws_security_group" "rds" {
  name_prefix = "${var.name}-rds-"
  description = "Allow Postgres from EKS nodes only"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Postgres from EKS nodes"
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [var.eks_node_security_group_id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}

module "rds" {
  source  = "terraform-aws-modules/rds/aws"
  version = "~> 6.10"

  identifier = "${var.name}-postgres"

  engine               = "postgres"
  engine_version       = var.postgres_version
  family               = var.db_parameter_group_family
  major_engine_version = var.postgres_major_version
  instance_class       = var.instance_class

  allocated_storage     = var.allocated_storage_gb
  max_allocated_storage = var.max_allocated_storage_gb
  storage_type          = "gp3"
  storage_encrypted     = true
  kms_key_id            = var.kms_key_arn

  db_name  = var.database_name
  username = var.master_username
  port     = 5432
  # RDS creates + rotates the master password itself, stored in Secrets
  # Manager - External Secrets Operator reads it from there rather than
  # Terraform ever holding a plaintext password in state.
  manage_master_user_password = true

  multi_az               = var.multi_az
  db_subnet_group_name   = var.db_subnet_group_name
  vpc_security_group_ids = [aws_security_group.rds.id]

  backup_retention_period = var.backup_retention_days
  deletion_protection     = var.deletion_protection
  skip_final_snapshot     = !var.deletion_protection

  performance_insights_enabled = true
  monitoring_interval          = 60
  create_monitoring_role       = true

  parameters = [
    {
      name  = "rds.force_ssl"
      value = "1"
    }
  ]

  tags = var.tags
}
