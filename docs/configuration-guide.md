# Detailed guide to Pulumi Multi-Stack configuration

## Introduction

This guide describes the structure and use of a unified configuration for a Pulumi Multi-Stack architecture. The configuration is organized as YAML files located in the `config/` directory and provides a single source of settings for all infrastructure stacks in different environments.

## General configuration structure

Each configuration file (e.g., `development.yaml`, `production.yaml`) has the following hierarchical structure:

```yaml
# --- Metadata ---
environment_name: "environment_name"
target_cloud: "cloud"  # aws | azure | gcp

# --- General Settings ---
general:
  # General parameters for all stacks

# --- Layer-specific settings ---
networking:
  # Network layer settings

iam:
  # IAM layer settings

vcs:
  # Version control layer settings

compute:
  # Compute layer settings

addons:
  # Addons layer settings

# --- Cloud-specific settings ---
cloud_specific:
  aws:
    # AWS-specific settings for all layers
  azure:
    # Azure-specific settings
  gcp:
    # GCP-specific settings
```

## Detailed description of sections

### 1. Metadata

```yaml
environment_name: "development"
target_cloud: "aws"
```

-   **environment_name** — the name of the environment, used in resource names and tags
-   **target_cloud** — the target cloud for deployment (`aws`, `azure`, `gcp`)

### 2. General settings

```yaml
general:
  default_region: "eu-north-1"
  default_tags:
    Environment: "development"
    ManagedBy: "Pulumi"
    CostCenter: "dev-team"
```

-   **default_region** — the default region for cloud resources
-   **default_tags** — tags added to all resources (where applicable)

### 3. Network infrastructure layer

```yaml
networking:
  cidr_block: "10.10.0.0/16"
  availability_zones: "eu-north-1a,eu-north-1b"
  vpc_endpoints_enabled: true
```

-   **cidr_block** — the CIDR range for the VPC
-   **availability_zones** — availability zones (comma-separated)
-   **vpc_endpoints_enabled** — enable VPC Endpoints to improve security

### 4. IAM layer

```yaml
iam:
  admin_group_name: "infra-admins-development"
```

-   **admin_group_name** — the name of the infrastructure administrators group

### 5. Version control system (VCS) layer

```yaml
vcs:
  repo_name_prefix: "development-helm"
  charts_repo_name: "development-helm-charts"
  apps_repo_names:
    - "frontend"
    - "backend"
    - "keycloak"
    - "airflow"
```

-   **repo_name_prefix** — the prefix for CodeCommit repository names
-   **charts_repo_name** — the name of the repository for Helm charts
-   **apps_repo_names** — a list of applications for which separate configuration repositories are created

### 6. Compute layer

```yaml
compute:
  cluster_name: "esim-test-cluster"
  k8s_version: "1.29"
  node_count: 2
  max_node_count: 2
  node_type: "t3.medium"
  private_cluster: false
  s3_buckets: "esim-test-tbot,test-venta-cdr"

  # DB settings
  db_engine: "postgresql"
  db_engine_version: "16.8"
  db_instance_class: "db.t3.micro"

  # SSM Bastion
  ssm_bastion_users: "user1,user2,user3"

  # SSH Keys
  ssh_public_bastion_key: "ssh-rsa AAAA..."
  ssh_public_builder_key: "ssh-rsa AAAA..."
  ssh_public_nodegroup_key: "ssh-rsa AAAA..."

  # Kafka
  kafka_enabled: false  # Disable MSK by default
  strimzi_enabled: true  # Enable Strimzi

  # Other components
  airflow_enabled: true  # Enable Apache Airflow
  keycloak_enabled: true # Enable Keycloak
  superset_enabled: true # Enable Apache Superset

  # Component versions
  kafka_version: "3.8.0"
  kafka_replication_factor: 1
  kafka_min_insync_replicas: 1
  kafka_num_partitions: 3
  kafka_retention_hours: 24
  airflow_version: "2.7.3"
  keycloak_version: "22.0.4"
  superset_version: "3.0.2"
```

-   **cluster_name** — the name of the EKS cluster
-   **k8s_version** — the Kubernetes version
-   **node_count** — the initial number of nodes
-   **max_node_count** — the maximum number of nodes with auto-scaling
-   **node_type** — the instance type for the nodes
-   **private_cluster** — a flag for a private cluster (without a public endpoint)
-   **s3_buckets** — a list of S3 buckets (comma-separated)
-   **db_engine** — the database type
-   **db_engine_version** — the database version
-   **db_instance_class** — the instance class for the database
-   **ssm_bastion_users** — users with access to the SSM Bastion
-   **ssh_public_*_key** — public SSH keys for accessing instances
-   **kafka_enabled** — enable AWS MSK (Managed Streaming for Kafka)
-   **strimzi_enabled** — enable Strimzi (Kafka for Kubernetes)
-   **airflow_enabled** — enable Apache Airflow
-   **keycloak_enabled** — enable Keycloak
-   **superset_enabled** — enable Apache Superset
-   **kafka_version** — the Kafka version for Strimzi or MSK
-   **kafka_*** — other Kafka cluster settings
-   **airflow_version** — the Apache Airflow version
-   **keycloak_version** — the Keycloak version
-   **superset_version** — the Apache Superset version

### 7. Addons layer

```yaml
addons:
  route53_zone_id: "Z01348952SIZSPP8PS0F9"
  ghcr_namespace: "default"
  ghcr_secret_name: "ghcr-secret"

  # SSL/TLS certificate for HTTPS
  certificate_arn: "arn:aws:acm:eu-north-1:123456789012:certificate/example-certificate-id"

  # AWS Load Balancer Controller
  aws_lb_controller_enabled: true

  # EBS CSI Driver
  ebs_csi_driver_enabled: true

  # External DNS
  external_dns_enabled: true

  # Secrets Manager
  secrets_manager_enabled: true

  # ArgoCD
  argocd_enabled: true

  # EKS Users
  eks_usernames:
    - "user1"
    - "user2"
    - "user3"
```

-   **route53_zone_id** — the Route53 zone ID for integration with ExternalDNS
-   **ghcr_namespace** — the namespace for the GitHub Container Registry secret
-   **ghcr_secret_name** — the name of the secret for the GitHub Container Registry
-   **certificate_arn** — the ARN of the ACM certificate for HTTPS connections (used in ingress resources)
-   **aws_lb_controller_enabled** — enable the AWS Load Balancer Controller
-   **ebs_csi_driver_enabled** — enable the EBS CSI Driver
-   **external_dns_enabled** — enable ExternalDNS
-   **secrets_manager_enabled** — enable the AWS Secrets Manager CSI Driver
-   **argocd_enabled** — enable ArgoCD for GitOps
-   **eks_usernames** — a list of EKS users to be added to the `aws-auth` ConfigMap

### 8. Cloud-specific settings

```yaml
cloud_specific:
  aws:
    account_id: 123456789012
    region: "${general.default_region}"

    networking:
      enable_nat_gateway: true
      single_nat_gateway: false
      public_subnet_tags:
        "kubernetes.io/role/elb": "1"
      private_subnet_tags:
        "kubernetes.io/role/internal-elb": "1"

      # VPC Endpoints
      enable_s3_endpoint: true
      enable_dynamodb_endpoint: true
      enable_ec2_endpoint: true
      enable_eks_endpoint: true
      # ... other endpoints

    iam:
      eks_admin_role_name: "MyEksAdminRole-${environment_name}"
      node_group_role_name: "MyNodeGroupRole-${environment_name}"

    compute:
      eks_node_instance_type: "${compute.node_type}"
      db_instance_class: "${compute.db_instance_class}"

    addons:
      ebs_csi_driver_version: "latest"
```

-   **account_id** — the AWS account ID
-   **region** — the AWS region (can reference the value from `general.default_region`)
-   **networking** — AWS-specific network settings
    -   **enable_nat_gateway** — enable NAT Gateway
    -   **single_nat_gateway** — use a single NAT Gateway for all private subnets
    -   **public/private_subnet_tags** — tags for public/private subnets
    -   **enable_*_endpoint** — VPC Endpoint settings
-   **iam** — AWS-specific IAM settings
-   **compute** — AWS-specific compute settings
-   **addons** — AWS-specific addon settings

## Using variables and references

The configuration supports references to other values using the `${...}` syntax:

```yaml
cloud_specific:
  aws:
    region: "${general.default_region}"
    compute:
      eks_node_instance_type: "${compute.node_type}"
```

This avoids duplicating values and ensures consistency of settings.

## Configuration processing

The unified configuration file is processed by the `setup_config.py` script, which:

1.  Loads the configuration file for the specified environment
2.  Filters the settings related to the specified layer and cloud
3.  Sets these settings in the configuration of the corresponding Pulumi stack

Example of use:

```bash
python scripts/setup_config.py --env development --cloud aws --stack-type network
```

This script is automatically called by the CI/CD workflow before each `pulumi up` run.

## Configuration recommendations

### Using separate sections for layers

Try to group settings by their respective layers. For example, all network-related settings should be in the `networking` section, not scattered throughout the file.

### Cloud-agnostic approach

Whenever possible, use cloud-agnostic parameter names in the main sections (`networking`, `compute`, etc.), and place cloud-specific details in the corresponding subsections in `cloud_specific`.

### Sequence of settings

Follow the sequence of settings from general to specific:
1.  General settings for all layers
2.  Settings for a specific layer
3.  Cloud-specific settings

### Overriding values

If the same value is defined in several places, the priority is as follows (from lowest to highest):
1.  General settings (`general`)
2.  Layer settings (`networking`, `compute`, etc.)
3.  Cloud-specific settings (`cloud_specific.<cloud>.<layer>`)

## Example of a complete configuration

```yaml
# config/development.yaml

# --- Metadata ---
environment_name: "development"
target_cloud: "aws"

# --- General Settings ---
general:
  default_region: "eu-north-1"
  default_tags:
    Environment: "development"
    ManagedBy: "Pulumi"
    CostCenter: "dev-team"

# --- Layer: Network (Networking) ---
networking:
  cidr_block: "10.10.0.0/16"
  availability_zones: "eu-north-1a,eu-north-1b"
  vpc_endpoints_enabled: true

# --- Layer: Access (IAM) ---
iam:
  admin_group_name: "infra-admins-development"

# --- Layer: Compute and Data ---
compute:
  cluster_name: "esim-test-cluster"
  k8s_version: "1.29"
  node_count: 2
  max_node_count: 2
  node_type: "t3.medium"
  private_cluster: false
  s3_buckets: "esim-test-tbot,test-venta-cdr"

  # DB settings
  db_engine: "postgresql"
  db_engine_version: "16.8"
  db_instance_class: "db.t3.micro"

  # SSM Bastion
  ssm_bastion_users: "oleksandr_slusenko,whitebelk@gmail.com,borisp"

  # SSH Keys
  ssh_public_bastion_key: "ssh-rsa AAAA..."
  ssh_public_builder_key: "ssh-rsa AAAA..."
  ssh_public_nodegroup_key: "ssh-rsa AAAA..."

  # Kafka settings
  kafka_enabled: false
  kafka_version: "3.4.0"
  kafka_replication_factor: 2
  kafka_min_insync_replicas: 1
  kafka_num_partitions: 3
  kafka_retention_hours: 24
  kafka_instance_type: "kafka.t3.small"
  amount_of_nodes: 3

# --- Layer: Cluster Addons ---
addons:
  route53_zone_id: "Z01348952SIZSPP8PS0F9"
  ghcr_namespace: "default"
  ghcr_secret_name: "ghcr-secret"

  # Certificate ARN for HTTPS
  certificate_arn: "arn:aws:acm:eu-north-1:375693182642:certificate/e64b8579-672e-4632-94aa-543fb6cb1aa2"

  # AWS Load Balancer Controller
  aws_lb_controller_enabled: true

  # EBS CSI Driver
  ebs_csi_driver_enabled: true

  # External DNS
  external_dns_enabled: true

  # Secrets Manager
  secrets_manager_enabled: true

  # ArgoCD for GitOps
  argocd_enabled: true

  # EKS Users - simplified list of user names
  eks_usernames:
    - "anton_shaposhnikov"
    - "mordechai"
    - "daniel_goldberg"
    - "gal_olshinka"
    - "oleksandr_slusenko"

# --- Version Control System (VCS) ---
vcs:
  repo_name_prefix: "development-helm"
  charts_repo_name: "development-helm-charts"
  apps_repo_names:
    - "frontend"
    - "backend"
    - "keycloak"
    - "airflow"

# --- AWS-specific settings ---
cloud_specific:
  aws:
    account_id: 375693182642
    region: "${general.default_region}"

    networking:
      enable_nat_gateway: true
      single_nat_gateway: false
      public_subnet_tags:
        "kubernetes.io/role/elb": "1"
      private_subnet_tags:
        "kubernetes.io/role/internal-elb": "1"

      # Gateway Endpoints (free)
      enable_s3_endpoint: true
      enable_dynamodb_endpoint: true

      # Interface Endpoints (paid)
      enable_ec2_endpoint: true
      enable_eks_endpoint: true
      enable_elb_endpoint: true
      enable_sts_endpoint: true
      enable_kms_endpoint: true
      enable_secretsmanager_endpoint: true
      enable_logs_endpoint: false
      enable_ssm_endpoint: true
      enable_ssmmessages_endpoint: true
      enable_ec2messages_endpoint: true
      enable_rds_endpoint: true

    iam:
      eks_admin_role_name: "MyEksAdminRole-${environment_name}"
      node_group_role_name: "MyNodeGroupRole-${environment_name}"

    compute:
      eks_node_instance_type: "${compute.node_type}"
      db_instance_class: "${compute.db_instance_class}"

    addons:
      ebs_csi_driver_version: "latest"
```

## Conclusion

This configuration system provides:

1.  **A single source of truth** for all infrastructure settings
2.  **Separation by layers** for clear organization of parameters
3.  **Cloud-specific settings** in separate sections
4.  **Reuse of values** through a system of references
5.  **Flexibility of configuration** for different environments

This approach significantly simplifies infrastructure management and reduces the risk of errors when configuring different stacks and environments.
