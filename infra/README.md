# docforge production infrastructure

Local dev uses `docker-compose.yml` at the repo root. This directory (plus
`charts/` and `gitops/` at the repo root) is the production path: EKS on
AWS, provisioned by Terraform, deployed via Argo CD GitOps.

## Layout

```
infra/
├── terraform/
│   ├── modules/            vpc, eks, rds, elasticache, s3, kms, external-secrets
│   └── environments/prod/  the actual deployable root module
├── litellm/config.yaml     local dev LiteLLM proxy config (docker-compose)
└── postgres/                local dev Postgres init script (docker-compose)

charts/
├── docforge-api/            FastAPI service
├── docforge-worker/         Celery worker (same image as docforge-api, different command)
└── docforge-web/            Next.js app

gitops/
├── bootstrap/                the two manifests you apply by hand once
├── apps-of-apps/             Argo CD Application manifests (one per component)
├── values/                   Helm value overrides, ours and upstream charts'
└── manifests/                raw k8s YAML (namespace, ClusterSecretStore, Istio mTLS policy)
```

## Bootstrap sequence (once, per environment)

1. **Terraform state backend** (not part of the Terraform config it stores
   state for - chicken-and-egg):
   ```bash
   aws s3api create-bucket --bucket docforge-tfstate-<account-id> --region us-east-1
   aws s3api put-bucket-versioning --bucket docforge-tfstate-<account-id> \
     --versioning-configuration Status=Enabled
   aws dynamodb create-table --table-name docforge-tflock \
     --attribute-definitions AttributeName=LockID,AttributeType=S \
     --key-schema AttributeName=LockID,KeyType=HASH \
     --billing-mode PAY_PER_REQUEST
   ```
   Update the bucket name in `terraform/environments/prod/versions.tf`.

2. **Provision AWS infra**:
   ```bash
   cd infra/terraform/environments/prod
   cp terraform.tfvars.example terraform.tfvars   # adjust region/CIDRs/sizing
   terraform init
   terraform plan
   terraform apply
   ```
   Note the outputs (`terraform output`) - `gitops/values/*.yaml` has
   several `REPLACE_*` placeholders that need these values (RDS endpoint,
   Redis endpoint, S3 bucket, IRSA role ARNs, account ID, VPC ID).

3. **Point kubectl at the new cluster**:
   ```bash
   $(terraform output -raw configure_kubectl)
   ```

4. **Populate real secrets** (Terraform only creates the Secrets Manager
   *container* with placeholder values - see
   `modules/external-secrets/main.tf`):
   ```bash
   aws secretsmanager put-secret-value \
     --secret-id docforge/api \
     --secret-string file://real-secrets.json
   ```
   `real-secrets.json` needs: `DATABASE_URL`, `REDIS_URL`,
   `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` (build these from the
   Terraform outputs + the RDS-managed master password at
   `rds_master_user_secret_arn`; ElastiCache uses `rediss://` since
   transit encryption is on), `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`,
   `LINEAR_WEBHOOK_SECRET`, `LITELLM_API_KEY`, `LANGFUSE_PUBLIC_KEY`,
   `LANGFUSE_SECRET_KEY`.

5. **Create Langfuse's and LiteLLM's own databases** on the same RDS
   instance (Terraform provisions one `docforge` database; these are
   siblings, same pattern as `infra/postgres/init-multiple-dbs.sh` locally):
   ```bash
   psql "<rds_endpoint>" -U docforge -c 'CREATE DATABASE langfuse;'
   psql "<rds_endpoint>" -U docforge -c 'CREATE DATABASE litellm;'
   ```

6. **Install Argo CD itself** (not managed by its own GitOps - has to
   exist first):
   ```bash
   kubectl create namespace argocd
   helm install argocd argo-cd --repo https://argoproj.github.io/argo-helm -n argocd
   ```

7. **Bootstrap everything else**:
   ```bash
   kubectl apply -f gitops/bootstrap/project.yaml
   kubectl apply -f gitops/bootstrap/root.yaml
   ```
   Argo CD takes it from here: `gitops/apps-of-apps/` Applications sync in
   `sync-wave` order (namespace/secrets → External Secrets Operator + AWS
   LB Controller + Istio base → istiod + mTLS policy → Langfuse + LiteLLM
   → docforge-api/worker → docforge-web).

8. **Build and push images** (`.github/workflows/build-and-push.yml`
   on merge to `main`), then set `image.tag` in
   `gitops/values/docforge-{api,worker,web}.prod.yaml` to match and push -
   Argo CD's auto-sync picks up the change.

9. **Run migrations** (not part of the Helm chart - a one-off, not a
   long-running workload):
   ```bash
   kubectl -n docforge run migrate --rm -it --restart=Never \
     --image=<ecr-registry>/docforge-api:<tag> \
     --command -- alembic upgrade head
   ```

10. **Apply Alembic migrations for the seed script and run it once**
    against prod to create the eval datasets (see
    `services/api/scripts/seed_langfuse_datasets.py`), if you want the
    same `docforge-{generate,drift,update}-eval` datasets in prod
    Langfuse that CI uses against its own ephemeral instance.

## Things to double-check before a real deploy

Everything here was written and structurally validated (YAML parses,
Helm template braces balance, Terraform module variable references
cross-check) without access to `terraform`, `helm`, `kubectl`, or a
Docker daemon in the environment this was built in - so none of it has
been applied against real AWS or rendered against a real cluster. Before
trusting it in production:

- **Lock files**: `services/api/uv.lock` and `pnpm-lock.yaml` don't exist
  yet (need `uv`/`pnpm` installed to generate them) - both Dockerfiles
  use `--frozen` and will fail to build until these are committed.
- **`helm lint` / `helm template --debug`** each chart.
- **`terraform validate` / `terraform plan`** the root module - community
  module versions (`~> 5.13` etc.) may have moved on since this was
  written; pin exact versions after a real `plan`.
- **Upstream Helm chart schemas** (`external-secrets`,
  `aws-load-balancer-controller`, `istio-base`/`istiod`, `langfuse`,
  `litellm-helm`) - the values files in `gitops/values/` are my best
  understanding of each chart's current fields, explicitly flagged inline
  wherever I was guessing at exact schema. Diff against each chart's
  actual `values.yaml` at the pinned `targetRevision`.
- **`<org>` placeholder**: every `gitops/*.yaml` and `gitops/bootstrap/*`
  manifest has `repoURL: https://github.com/<org>/docforge.git` - replace
  with the real repo URL everywhere (`grep -rl '<org>' gitops/`).
- **IAM role ARNs / account ID**: every `REPLACE_ACCOUNT_ID` /
  `REPLACE_WITH_TERRAFORM_OUTPUT_*` placeholder in `gitops/values/*.yaml`
  needs the real `terraform output` values filled in.
