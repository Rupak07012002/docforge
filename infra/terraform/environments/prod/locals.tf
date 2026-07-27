locals {
  common_tags = {
    Project     = "docforge"
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}
