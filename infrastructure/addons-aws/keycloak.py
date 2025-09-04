"""
Keycloak configuration for Pulumi and ArgoCD

This module handles the configuration of Keycloak
for deployment directly using Pulumi or through ArgoCD.
"""

import pulumi
import pulumi_kubernetes as k8s
from pulumi import ResourceOptions

def setup_keycloak(
    k8s_provider,
    environment_name,
    namespace="keycloak",
    keycloak_version="22.0.4",
    admin_user="admin",
    admin_password=None,
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    """
    Setup Keycloak directly with Pulumi
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        environment_name: Name of the environment (development, production, etc.)
        namespace: Namespace to install Keycloak
        keycloak_version: Version of Keycloak to install
        admin_user: Keycloak admin username
        admin_password: Keycloak admin password
        depends_on: Dependencies for the resources
        
    Returns:
        Dictionary of created resources
    """
    
    # Create Keycloak namespace
    ns = k8s.core.v1.Namespace(
        f"{environment_name}-keycloak-ns",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name=namespace
        ),
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=depends_on or []
        )
    )
    
    # Create admin password secret if provided
    admin_secret = None
    if admin_password:
        admin_secret = k8s.core.v1.Secret(
            f"{environment_name}-keycloak-admin",
            metadata=k8s.meta.v1.ObjectMetaArgs(
                name="keycloak-admin",
                namespace=namespace
            ),
            string_data={
                "username": admin_user,
                "password": admin_password
            },
            opts=ResourceOptions(
                provider=k8s_provider,
                depends_on=[ns]
            )
        )
    
    # Install Keycloak using Bitnami Helm chart
    keycloak_chart = k8s.helm.v3.Release(
        f"{environment_name}-keycloak",
        chart="keycloak",
        version=keycloak_version,
        repository_opts=k8s.helm.v3.RepositoryOptsArgs(
            repo="https://charts.bitnami.com/bitnami"
        ),
        namespace=namespace,
        values={
            "auth": {
                "adminUser": admin_user,
                "existingSecret": "keycloak-admin" if admin_password else None
            },
            "service": {
                "type": "ClusterIP"
            },
            "ingress": {
                "enabled": True,
                "annotations": {
                    "kubernetes.io/ingress.class": "alb",
                    "alb.ingress.kubernetes.io/scheme": "internet-facing",
                    "alb.ingress.kubernetes.io/target-type": "ip",
                    "alb.ingress.kubernetes.io/listen-ports": '[{"HTTP": 80}, {"HTTPS": 443}]',
                    "alb.ingress.kubernetes.io/ssl-redirect": "443",
                    "alb.ingress.kubernetes.io/group.name": f"{environment_name}-keycloak",
                    # Get certificate ARN from Pulumi config if available
                    "alb.ingress.kubernetes.io/certificate-arn": config.get("certificate_arn") or ""
                }
            },
            "resources": {
                "limits": {
                    "cpu": "1000m",
                    "memory": "1Gi"
                },
                "requests": {
                    "cpu": "500m",
                    "memory": "512Mi"
                }
            },
            "postgresql": {
                "resources": {
                    "limits": {
                        "cpu": "500m",
                        "memory": "512Mi"
                    },
                    "requests": {
                        "cpu": "250m",
                        "memory": "256Mi"
                    }
                }
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=[ns, admin_secret] if admin_secret else [ns]
        )
    )
    
    return {
        "namespace": ns,
        "chart": keycloak_chart,
        "admin_secret": admin_secret
    }

def setup_keycloak_app(
    k8s_provider,
    argocd_namespace,
    environment_name,
    source_repo_url,
    namespace="keycloak",
    keycloak_version="22.0.4",
    admin_password_secret_name=None,
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    # Get certificate ARN if available
    certificate_arn = config.get("certificate_arn") or ""
    """
    Create ArgoCD application for Keycloak
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        argocd_namespace: Namespace where ArgoCD is installed
        environment_name: Name of the environment (development, production, etc.)
        source_repo_url: Git repository URL with Helm charts
        namespace: Namespace to install Keycloak
        keycloak_version: Version of Keycloak to install
        admin_password_secret_name: Name of existing secret with admin credentials
        depends_on: Dependencies for the resources
        
    Returns:
        The ArgoCD application resource
    """
    
    # Create ArgoCD application for Keycloak
    keycloak_app = k8s.apiextensions.CustomResource(
        f"{environment_name}-keycloak-app",
        api_version="argoproj.io/v1alpha1",
        kind="Application",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="keycloak",
            namespace=argocd_namespace
        ),
        spec={
            "project": "default",
            "source": {
                "repoURL": source_repo_url,
                "targetRevision": "HEAD",
                "path": "pulumi/helm-charts/keycloak",
                "helm": {
                    "values": f"""
namespace: {namespace}
keycloak:
  version: {keycloak_version}
  ingress:
    enabled: true
    annotations:
      alb.ingress.kubernetes.io/certificate-arn: {certificate_arn}
  auth:
    adminUser: admin
    existingSecret: {admin_password_secret_name if admin_password_secret_name else "null"}
"""
                }
            },
            "destination": {
                "server": "https://kubernetes.default.svc",
                "namespace": namespace
            },
            "syncPolicy": {
                "automated": {
                    "prune": True,
                    "selfHeal": True
                },
                "syncOptions": [
                    "CreateNamespace=true"
                ]
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=depends_on or []
        )
    )
    
    return keycloak_app