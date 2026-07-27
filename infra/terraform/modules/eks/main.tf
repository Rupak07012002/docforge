# Wraps the community terraform-aws-modules/eks module - the standard,
# widely reviewed way to provision an EKS control plane + managed node
# groups + IRSA (OIDC provider) wiring.

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.31"

  cluster_name    = var.cluster_name
  cluster_version = var.kubernetes_version

  vpc_id                         = var.vpc_id
  subnet_ids                     = var.private_subnet_ids
  cluster_endpoint_public_access = var.cluster_endpoint_public_access

  # Encrypts k8s Secrets at rest with our own KMS key rather than the
  # AWS-managed default - see modules/kms.
  cluster_encryption_config = {
    resources        = ["secrets"]
    provider_key_arn = var.kms_key_arn
  }

  cluster_addons = {
    coredns = {
      most_recent = true
    }
    kube-proxy = {
      most_recent = true
    }
    vpc-cni = {
      most_recent = true
    }
    aws-ebs-csi-driver = {
      most_recent              = true
      service_account_role_arn = module.ebs_csi_irsa.iam_role_arn
    }
  }

  # Enables the OIDC provider that IRSA (External Secrets, EBS CSI, ALB
  # controller, docforge-api/worker service accounts, ...) authenticates
  # against.
  enable_irsa = true

  eks_managed_node_group_defaults = {
    ami_type = "AL2023_x86_64_STANDARD"
  }

  eks_managed_node_groups = {
    general = {
      instance_types = var.general_node_instance_types
      capacity_type  = "ON_DEMAND"
      min_size       = var.general_node_min_size
      max_size       = var.general_node_max_size
      desired_size   = var.general_node_desired_size
      labels = {
        "docforge.io/node-pool" = "general"
      }
    }

    spot = {
      instance_types = var.spot_node_instance_types
      capacity_type  = "SPOT"
      min_size       = var.spot_node_min_size
      max_size       = var.spot_node_max_size
      desired_size   = var.spot_node_desired_size
      labels = {
        "docforge.io/node-pool" = "spot"
      }
      taints = {
        spot = {
          key    = "docforge.io/spot"
          value  = "true"
          effect = "NO_SCHEDULE"
        }
      }
    }
  }

  tags = var.tags
}

# IRSA role for the EBS CSI driver add-on (persistent volumes for
# anything stateful we end up running in-cluster, e.g. Langfuse's own
# dependencies if not using their managed equivalents).
module "ebs_csi_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.48"

  role_name             = "${var.cluster_name}-ebs-csi"
  attach_ebs_csi_policy = true

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["kube-system:ebs-csi-controller-sa"]
    }
  }

  tags = var.tags
}

# IRSA role for the AWS Load Balancer Controller (provisions ALBs/NLBs
# for Ingress resources - installed via its own Helm chart in gitops/,
# this just grants it the AWS permissions to do so).
module "aws_lb_controller_irsa" {
  source  = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version = "~> 5.48"

  role_name                              = "${var.cluster_name}-aws-lb-controller"
  attach_load_balancer_controller_policy = true

  oidc_providers = {
    main = {
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["kube-system:aws-load-balancer-controller"]
    }
  }

  tags = var.tags
}
