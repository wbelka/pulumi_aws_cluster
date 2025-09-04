# Integrating Helm charts and ArgoCD for GitOps

## Overview

This repository contains Infrastructure as Code for deploying and managing applications in a Kubernetes cluster using Pulumi, Helm, and ArgoCD to implement GitOps principles.

## Created components

### 1. Helm charts for applications

The following charts have been created in the `./helm-charts/` directory:

-   **apps** - the main "app-of-apps" chart for ArgoCD, which manages all applications
-   **frontend** - a chart for the frontend application
-   **backend** - a chart for the backend application
-   **keycloak** - a chart for the Keycloak authentication service
-   **strimzi** - a chart for installing Kafka on Kubernetes
-   **airflow** - a chart for orchestrating workflows
-   **superset** - a chart for the analytics platform

### 2. Integration with Pulumi

The following components have been added to the `./pulumi/infrastructure/addons-aws/` module:

-   Installation of ArgoCD using Helm
-   Configuration of ArgoCD access to Git repositories
-   Integration with AWS Load Balancer Controller to create ingress resources
-   Creation of the initial "apps-of-apps" GitOps application

### 3. Scripts and utilities

-   `./scripts/deploy_app_charts.sh` - a script for deploying applications via ArgoCD
-   Additional Python modules for integration with Pulumi

### 4. GitHub Actions for CI/CD

-   `deploy-infrastructure.yml` - a workflow for the sequential creation and updating of infrastructure components
-   `destroy-infrastructure.yml` - a workflow for the sequential deletion of infrastructure components

### 5. Documentation

-   `./docs/helm-argocd-deployment.md` - documentation on architecture and deployment
-   `./docs/installation-guide.md` - installation guide
-   `./docs/github-actions-guide.md` - guide to using GitHub Actions
-   `./README-ARGOCD-HELM.md` - this file, containing an overview of the solution

## Architecture

### "App of Apps" pattern

```
ArgoCD
└── apps (main application)
    ├── frontend
    ├── backend
    ├── keycloak
    ├── strimzi
    ├── superset
    └── airflow
```

### AWS Infrastructure (Pulumi)

```
Pulumi stacks
├── network-aws-{env}
├── iam-aws-{env}
├── compute-aws-{env}
└── addons-aws-{env} (includes ArgoCD)
```

## Environment configuration

Separate configuration files have been created for each environment:

1.  **Pulumi:**
    -   `./pulumi/infrastructure/config/development.yaml`
    -   `./pulumi/infrastructure/config/production.yaml`

2.  **ArgoCD/Helm:**
    -   `./helm-charts/apps/values-development.yaml`
    -   `./helm-charts/apps/values-production.yaml`

## Solution features

1.  **Flexibility:** Each application can be independently configured and updated
2.  **GitOps:** All changes to the infrastructure and applications are managed through Git
3.  **AWS integration:** Integration with AWS services (ALB, RDS, etc.) is configured
4.  **Scalability:** It is easy to add new applications to the existing infrastructure
5.  **Automation:** Minimal manual intervention after initial setup
6.  **CI/CD:** Automated deployment and deletion of infrastructure via GitHub Actions

## Use cases

### Deploying a new environment via GitHub Actions

1.  Go to GitHub Actions
2.  Select the "Deploy Infrastructure" workflow
3.  Run the workflow with the parameters:
    -   Environment: development
    -   Cloud: aws
    -   Stack type: all

### Manual deployment of a new environment

```bash
# Create and configure the infrastructure
cd pulumi/infrastructure/addons-aws
pulumi stack select addons-aws-development --create
pulumi config set addons:argocd_enabled true
pulumi config set addons:argocd_apps_enabled true
pulumi up

# Deploy applications
./scripts/deploy_app_charts.sh development
```

### Adding a new application

1.  Create a new Helm chart in `./helm-charts/my-new-app/`
2.  Add it to `./helm-charts/apps/values-{env}.yaml`:
    ```yaml
    applications:
      my-new-app:
        enabled: true
        namespace: default
        source:
          repoURL: https://github.com/your-org/your-repo.git
          path: helm-charts/my-new-app
          targetRevision: HEAD
        values:
          # Application configuration
    ```
3.  Apply the changes via ArgoCD

## Requirements

-   AWS account with administrator rights
-   Kubernetes cluster (EKS)
-   Pulumi CLI
-   kubectl
-   Helm
-   ArgoCD CLI (optional)
-   GitHub repository with configured GitHub Actions

## Repository structure

```
cluster-automation/
├── helm-charts/                   # Directory with Helm charts
│   ├── apps/                      # Main "apps-of-apps" chart for ArgoCD
│   ├── frontend/                  # Chart for the frontend application
│   ├── backend/                   # Chart for the backend application
│   └── ...                        # Other application charts
├── pulumi/
│   └── infrastructure/
│       ├── addons-aws/            # Manage cluster add-ons, including ArgoCD
│       │   ├── __main__.py        # Main Pulumi module
│       │   ├── argocd_apps.py     # Module for managing ArgoCD
│       │   ├── Pulumi.yaml        # Pulumi configuration
│       │   └── requirements.txt   # Python dependencies
│       ├── .github/workflows/     # GitHub Actions workflows
│       │   ├── deploy-infrastructure.yml
│       │   └── destroy-infrastructure.yml
│       └── ...                    # Other Pulumi stacks
├── scripts/
│   └── deploy_app_charts.sh       # Script for deploying applications
└── docs/
    ├── helm-argocd-deployment.md  # Architecture documentation
    ├── installation-guide.md      # Installation guide
    └── github-actions-guide.md    # GitHub Actions guide
```

## Additional Information

More detailed information can be found in the documentation:
-   [Architecture and deployment](./docs/helm-argocd-deployment.md)
-   [Installation guide](./docs/installation-guide.md)
-   [Using GitHub Actions](./docs/github-actions-guide.md)
