# Raw resources rather than a wrapper module - ElastiCache setup is
# simple enough that a community module doesn't buy much here.

resource "aws_elasticache_subnet_group" "this" {
  name       = "${var.name}-redis"
  subnet_ids = var.database_subnet_ids
  tags       = var.tags
}

resource "aws_security_group" "redis" {
  name_prefix = "${var.name}-redis-"
  description = "Allow Redis from EKS nodes only"
  vpc_id      = var.vpc_id

  ingress {
    description     = "Redis from EKS nodes"
    from_port       = 6379
    to_port         = 6379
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

# transit_encryption_enabled means clients must connect with `rediss://`
# (TLS), not `redis://` - REDIS_URL / CELERY_BROKER_URL /
# CELERY_RESULT_BACKEND in the docforge/api Secrets Manager secret need
# that scheme.
resource "aws_elasticache_replication_group" "this" {
  replication_group_id = "${var.name}-redis"
  description           = "docforge Celery broker/backend"

  engine         = "redis"
  engine_version = var.redis_engine_version
  node_type      = var.node_type
  port           = 6379

  num_cache_clusters         = var.multi_az ? var.num_cache_clusters : 1
  automatic_failover_enabled = var.multi_az
  multi_az_enabled           = var.multi_az

  subnet_group_name = aws_elasticache_subnet_group.this.name
  security_group_ids = [aws_security_group.redis.id]

  at_rest_encryption_enabled = true
  transit_encryption_enabled = true
  kms_key_id                 = var.kms_key_arn

  auto_minor_version_upgrade = true
  snapshot_retention_limit   = 3
  snapshot_window            = "05:00-06:00"
  maintenance_window         = "mon:06:30-mon:07:30"

  tags = var.tags
}
