terraform {
  required_version = ">= 1.9"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  # Bootstrap this bucket + table ONCE, outside this config (chicken-and-egg:
  # Terraform can't create the backend it's about to store its own state
  # in). e.g.:
  #   aws s3api create-bucket --bucket docforge-tfstate-<account-id> --region us-east-1
  #   aws s3api put-bucket-versioning --bucket docforge-tfstate-<account-id> \
  #     --versioning-configuration Status=Enabled
  #   aws dynamodb create-table --table-name docforge-tflock \
  #     --attribute-definitions AttributeName=LockID,AttributeType=S \
  #     --key-schema AttributeName=LockID,KeyType=HASH \
  #     --billing-mode PAY_PER_REQUEST
  backend "s3" {
    bucket         = "docforge-tfstate-REPLACE_WITH_ACCOUNT_ID"
    key            = "docforge/prod/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "docforge-tflock"
    encrypt        = true
  }
}
