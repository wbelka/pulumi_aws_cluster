# Deploying applications using Helm Charts and ArgoCD

## Overview

This documentation describes the architecture and process of deploying applications using Helm Charts and ArgoCD in an AWS infrastructure. The implementation follows the GitOps approach, where all changes to the application configuration are controlled through Git.

## Solution architecture

### General structure

The application deployment architecture is based on the following components:

1.  **Helm Charts** - packages for describing Kubernetes application resources
2.  **ArgoCD** - a tool for GitOps that automatically applies changes from Git to the cluster
3.  **Pulumi** - for automating the infrastructure setup process, including the installation of ArgoCD
4.  **AWS EKS** - a managed Kubernetes service for running applications

### Repository structure

```
cluster-automation/
├── pulumi/
│   ├── helm-charts/               # Directory with Helm charts
│   │   ├── apps/                  # Main "apps-of-apps" chart for ArgoCD
│   │   ├── common-lib/            # Common libraries and templates for charts
│   │   ├── frontend/              # Chart for the frontend application
│   │   ├── backend/               # Chart for the backend application
│   │   ├── keycloak/              # Chart for Keycloak
│   │   ├── strimzi/               # Chart for Strimzi (Kafka)
│   │   ├── superset/              # Chart for Superset
│   │   └── airflow/               # Chart for Airflow
│   ├── infrastructure/
│   │   ├── addons-aws/            # Manage cluster add-ons, including ArgoCD
│   │   ├── compute-aws/           # Manage computing resources
│   │   └── ...
├── scripts/
│   └── deploy_app_charts.sh       # Script for deploying applications
└── docs/
    └── helm-argocd-deployment.md  # This document
```

### "App of Apps" pattern

To organize multiple applications in a cluster, the "App of Apps" pattern is used in ArgoCD. This allows you to manage all applications centrally through a single main Application resource.

```
apps (root application)
├── frontend
├── backend
├── keycloak
├── strimzi
├── superset
└── airflow
```

## Deployment process

### Infrastructure preparation

1.  Deploying the basic AWS infrastructure using Pulumi:
    ```bash
    cd ./pulumi/infrastructure/network-aws
    pulumi up

    cd ../iam-aws
    pulumi up

    cd ../compute-aws
    pulumi up
    ```

2.  Installing ArgoCD and the necessary add-ons:
    ```bash
    cd ../addons-aws
    pulumi up
    ```

### Application configuration

1.  Creating or updating Helm charts in the `./pulumi/helm-charts/` directory.

2.  Updating the configuration for the desired environment:
    ```bash
    vi ./pulumi/helm-charts/apps/values-development.yaml
    ```

3.  Applying the configuration:
    ```bash
    ./scripts/deploy_app_charts.sh development
    ```

## Helm chart structure

### Apps Chart (Main chart for ArgoCD)

The main `apps` chart manages all applications in the cluster. It defines:
-   Which applications to deploy
-   From which repository to get the source code
-   Which configuration values to use

Example configuration of one application:
```yaml
applications:
  frontend:
    enabled: true
    namespace: default
    source:
      repoURL: https://github.com/your-org/your-repo.git
      path: pulumi/helm-charts/frontend
      targetRevision: HEAD
    values:
      replicaCount: 1
      image:
        repository: ghcr.io/quantum-soft-dev/esim-ui
        tag: latest
      ingress:
        enabled: true
        hostname: esim.development.global-sim.app
```

### Application Charts

Each application has its own Helm chart with the following standard structure:

```
frontend/
├── Chart.yaml           # Chart metadata
├── values.yaml          # Default values
└── templates/           # Kubernetes resource templates
    ├── _helpers.tpl     # Common helper functions
    ├── deployment.yaml  # Deployment template
    ├── service.yaml     # Service template
    └── ingress.yaml     # Ingress resource template
```

## Environment management

To manage different environments (development, production, etc.), the following are used:

1.  Separate configuration files in Pulumi:
    -   `./pulumi/infrastructure/config/development.yaml`
    -   `./pulumi/infrastructure/config/production.yaml`

2.  Separate value files for Helm in ArgoCD:
    -   `./pulumi/helm-charts/apps/values-development.yaml`
    -   `./pulumi/helm-charts/apps/values-production.yaml`

## Supported applications

1.  **Frontend** - user interface (React)
2.  **Backend** - server side of the application
3.  **Keycloak** - authentication and authorization service
4.  **Strimzi** - Kafka for Kubernetes (alternative to AWS MSK)
5.  **Superset** - a tool for analytics and data visualization
6.  **Airflow** - a platform for orchestrating workflows

## Additional Information

### Integration with AWS Load Balancer Controller

All Ingress resources are configured to work with the AWS Load Balancer Controller, which automatically creates an Application Load Balancer (ALB) in AWS.

### Configuring SSL/TLS for secure access

To provide HTTPS connections:

1.  Create a certificate in AWS Certificate Manager (ACM)
2.  Specify the ARN of this certificate in the Pulumi configuration in the `addons.certificate_arn` parameter
3.  The system will automatically add the `alb.ingress.kubernetes.io/certificate-arn` annotation to the ingress resources for:
    -   ArgoCD
    -   Keycloak
    -   Airflow
    -   Superset
    -   Strimzi (Kafka)
    -   Other components managed via ArgoCD
4.  HTTP traffic is automatically redirected to HTTPS using the `alb.ingress.kubernetes.io/ssl-redirect: "443"` annotation

Example configuration in the environment file:

```yaml
addons:
  certificate_arn: "arn:aws:acm:eu-north-1:123456789012:certificate/example-certificate-id"
```

Note that the ACM certificate must be created in the same region where the EKS cluster is running.

### Access to ArgoCD

After deployment, ArgoCD is available at the URL:
```
https://argocd.{environment}.global-sim.app
```

Login: `admin`
Password: The initial password is stored in the Kubernetes secret `argocd-initial-admin-secret` in the `argocd` namespace.

### Useful commands

Getting information about applications in ArgoCD:
```bash
argocd app list
```

Viewing the synchronization status of an application:
```bash
argocd app get apps
```

Manual start of synchronization:
```bash
argocd app sync apps
```

## Deployment requirements

1.  AWS CLI configured with the appropriate access rights
2.  kubectl configured to access the EKS cluster
3.  Pulumi CLI installed
4.  Helm installed
5.  ArgoCD CLI installed (optional for management)
