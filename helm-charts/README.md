# Helm Charts for the infrastructure

This directory contains Helm Charts for deploying infrastructure components using ArgoCD.

## Structure

The directory contains the following Helm Charts:

- **airflow** - Apache Airflow for orchestrating workflows
- **keycloak** - Keycloak for access management and authentication
- **superset** - Apache Superset for data visualization
- **strimzi** - Strimzi (Kafka) for working with data streams

## General settings

Global settings for all charts are located in the `global-values.yaml` file. This allows you to unify common settings between different environments.

## Installation using Pulumi

All components can be installed either directly via Pulumi or via ArgoCD, depending on the configuration values:

```yaml
# Component installation management
strimzi_enabled: true  # Enable Strimzi (Kafka for Kubernetes)
airflow_enabled: true  # Enable Apache Airflow
keycloak_enabled: true # Enable Keycloak
superset_enabled: true # Enable Apache Superset
```

## Installation using ArgoCD

If ArgoCD is enabled in the configuration (`argocd_enabled: true` and `argocd_apps_enabled: true`), the components will be installed via ArgoCD. 

To do this, each chart's template files have a `templates/applications` folder containing manifests for creating an ArgoCD Application.

## Component configuration

### Apache Airflow

Basic Airflow settings:
- Version: specified in `airflow_version`
- Executor: Celery (for scaling)
- Ingress: Configured for AWS ALB

### Keycloak

Basic Keycloak settings:
- Version: specified in `keycloak_version`
- Database: PostgreSQL (built-in)
- Ingress: Configured for AWS ALB

### Apache Superset

Basic Superset settings:
- Version: specified in `superset_version`
- Database: PostgreSQL (built-in)
- Redis: enabled for caching
- Ingress: Configured for AWS ALB

### Strimzi (Kafka)

Basic Strimzi settings:
- Kafka version: specified in `kafka_version`
- Replication: configured depending on the environment
- Storage: persistent via EBS

## Updating chart dependencies

Chart dependencies are updated automatically when Pulumi is run, if at least one of the components is enabled.
