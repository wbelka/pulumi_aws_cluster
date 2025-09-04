# Pulumi Multi-Stack Infrastructure

This project implements a modular, multi-layered approach to managing cloud infrastructure using Pulumi, following a multi-stack architecture. The infrastructure is organized into independent but interconnected layers that can be deployed and managed separately.

## Current project status

**We are currently in the process of creating Helm charts for applications and installing them using ArgoCD in AWS.**

## Architecture overview

The infrastructure is divided into the following layers:

1.  **Network Layer** - Basic network components (VPC, subnets, gateways, etc.)
2.  **IAM Layer** - Identity and access management resources (roles, policies, etc.)
3.  **VCS Layer** - Version control system resources (e.g., CodeCommit repositories)
4.  **Compute Layer** - Compute resources (EKS, RDS, EC2, etc.)
5.  **Addons Layer** - Cluster add-ons and auxiliary components, including ArgoCD for GitOps

Each layer is implemented as a separate Pulumi stack, which allows for independent lifecycle management while maintaining dependencies between layers.

## Directory structure

```
pulumi-infrastructure/
├── addons-aws/                           # AWS addons stack
│   ├── __main__.py                       # Main code for installing add-ons
│   ├── argocd_apps.py                    # Code for installing ArgoCD applications
│   ├── Pulumi.yaml                       # Project configuration
│   └── requirements.txt                  # Python dependencies
├── compute-aws/                          # AWS compute resources stack (EKS)
│   ├── __main__.py                       # Main code for creating an EKS cluster
│   ├── Pulumi.yaml
│   └── requirements.txt
├── config/                               # Unified configuration for environments
│   └── development.yaml                  # Development environment configuration
├── docs/                                 # Documentation
│   ├── configuration-guide.md            # Configuration guide
│   ├── helm-argocd-deployment.md         # Helm/ArgoCD deployment documentation
│   ├── installation-guide.md             # Installation guide
│   └── README-ARGOCD-HELM.md             # Helm/ArgoCD overview
├── iam-aws/                              # IAM stack for AWS
│   ├── __main__.py                       # Main code for creating roles and policies
│   ├── Pulumi.yaml
│   └── requirements.txt
├── network-aws/                          # AWS network stack
│   ├── __main__.py                       # Main code for creating VPC and subnets
│   ├── Pulumi.yaml
│   └── requirements.txt
├── scripts/                              # Helper scripts
│   ├── extract_outputs.py                # Extracting stack outputs
│   ├── load_outputs.py                   # Loading outputs
│   └── setup_config.py                   # Setting up configuration from a single file
├── vcs-aws/                              # Version control system stack for AWS
│   ├── __main__.py                       # Main code for CodeCommit
│   ├── Pulumi.yaml
│   └── requirements.txt
└── README.md                             # This file
```

## Deployment model

The infrastructure follows a multi-layered deployment model:

1.  The **Network Layer** is deployed first, creating all network components
2.  The **IAM Layer** is deployed next, using the outputs of the network layer
3.  The **VCS Layer** follows, potentially using outputs from IAM (e.g., for policies)
4.  The **Compute Layer** is deployed next, using outputs from the network and IAM layers
5.  The **Addons Layer** is deployed last, installing ArgoCD and other cluster components

Outputs from each layer are passed to subsequent layers through the CI/CD pipeline.

## ArgoCD and Helm Charts

The Addons layer installs ArgoCD to manage applications using GitOps. ArgoCD automatically tracks changes in the Git repository and applies new versions of Helm charts to the cluster.

### "App of Apps" pattern

We use the "App of Apps" approach, where one main ArgoCD Application manages all other applications:

```
apps-of-apps (root application)
├── frontend
├── backend
├── keycloak
├── superset
└── airflow
```

### Helm chart structure

Helm charts are stored in a separate Git repository with the following structure:

```
helm-charts/
├── apps/                      # Main "app-of-apps" chart for ArgoCD
│   ├── Chart.yaml
│   ├── values-development.yaml  # Values for the development environment
│   ├── values-production.yaml   # Values for production
│   └── templates/
│       └── application.yaml     # Template for ArgoCD Application
├── common-lib/                # Common libraries and templates
├── frontend/                  # Chart for the frontend application
├── backend/                   # Chart for the backend application
├── keycloak/                  # Chart for Keycloak
├── superset/                  # Chart for Superset
└── airflow/                   # Chart for Airflow
```

## Configuration

Each environment has a single unified configuration file in the `config/` directory. This file contains settings for all layers and clouds, organized in a hierarchical structure:

```yaml
# config/development.yaml

# --- Metadata ---
environment_name: "development"
target_cloud: "aws"  # Currently only AWS is supported

# --- General settings ---
general:
  default_region: "eu-north-1"
  default_tags:
    Environment: "${environment_name}"
    ManagedBy: "Pulumi"

# --- Layer settings ---
networking:
  cidr_block: "10.10.0.0/16"

iam:
  admin_group_name: "infra-admins-${environment_name}"

compute:
  k8s_version: "1.29"
  k8s_node_pool_defaults:
    min_size: 1
    max_size: 3

addons:
  argocd_enabled: true
  argocd_apps_enabled: true
  charts_repo_url: "https://github.com/your-org/your-repo.git"
  domain: "global-sim.app"

# --- Cloud-specific settings (AWS only) ---
cloud_specific:
  aws:
    region: "${general.default_region}"
    networking:
      enable_nat_gateway: true
      single_nat_gateway: true
      public_subnet_cidrs: ["10.10.1.0/24", "10.10.2.0/24"]
      private_subnet_cidrs: ["10.10.101.0/24", "10.10.102.0/24"]
```

## Deployment instructions

### Local development

1.  Clone the repository:

    ```bash
    git clone https://github.com/your-org/pulumi-infrastructure.git
    cd pulumi-infrastructure
    ```

2.  Deploy the network stack:

    ```bash
    cd network-aws
    pip install -r requirements.txt
    python ../scripts/setup_config.py --env development --cloud aws --stack-type network
    pulumi stack select network-aws-development --create
    pulumi up
    python ../scripts/extract_outputs.py --output-file /tmp/outputs/network.json
    ```

3.  Deploy the IAM stack:

    ```bash
    cd ../iam-aws
    pip install -r requirements.txt
    python ../scripts/setup_config.py --env development --cloud aws --stack-type iam
    python ../scripts/load_outputs.py --outputs-file /tmp/outputs/network.json
    pulumi stack select iam-aws-development --create
    pulumi up
    python ../scripts/extract_outputs.py --output-file /tmp/outputs/iam.json
    ```

4.  Similarly for the VCS and Compute stacks.

5.  Deploy the Addons stack with ArgoCD:

    ```bash
    cd ../addons-aws
    pip install -r requirements.txt
    python ../scripts/setup_config.py --env development --cloud aws --stack-type addons
    python ../scripts/load_outputs.py --outputs-file /tmp/outputs/compute.json
    pulumi stack select addons-aws-development --create
    pulumi up
    ```

### CI/CD Deployment

The infrastructure can be deployed automatically using GitHub Actions. The workflow performs the following actions:

-   Determines the target environment (development, production)
-   Deploys each layer sequentially
-   Extracts and passes outputs between layers
-   Authenticates to AWS

### Access to ArgoCD

After deployment, ArgoCD is available at the URL:

```
https://argocd.{environment}.global-sim.app
```

Or via port forwarding:

```bash
kubectl port-forward svc/argocd-server -n argocd 8080:443
```

The web interface will be available at: `https://localhost:8080`

## Additional Information

### Cluster add-ons

In addition to ArgoCD, the following components are installed in the cluster:

1.  **AWS Load Balancer Controller** - for creating AWS ALBs from Kubernetes Ingress resources
2.  **EBS CSI Driver** - for using EBS volumes as persistent storage
3.  **External DNS** (optional) - for automatically updating DNS records
4.  **Secrets Manager CSI Driver** (optional) - for accessing secrets from AWS Secrets Manager

### Best practices

1.  Always test changes in a development environment before applying them to production
2.  Use Git tagging to track stable versions of the infrastructure
3.  Document all changes made to the architecture
4.  Regularly check the status of ArgoCD Applications to detect drift

### Security considerations

-   Each environment has its own isolated state storage
-   Cross-account access is strictly prohibited
-   Credentials are managed securely through GitHub Secrets and OIDC federation
-   Access to ArgoCD is protected using Kubernetes RBAC

## Useful links

-   [Pulumi Documentation](https://www.pulumi.com/docs/)
-   [ArgoCD Documentation](https://argo-cd.readthedocs.io/)
-   [Helm Documentation](https://helm.sh/docs/)
-   [AWS EKS Documentation](https://docs.aws.amazon.com/eks/)