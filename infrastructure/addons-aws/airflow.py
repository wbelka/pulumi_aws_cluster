"""
Airflow configuration for Pulumi and ArgoCD

This module handles the configuration of Apache Airflow
for deployment directly using Pulumi or through ArgoCD.
"""

import pulumi
import pulumi_kubernetes as k8s
from pulumi import ResourceOptions

def setup_airflow(
    k8s_provider,
    environment_name,
    namespace="airflow",
    airflow_version="2.7.3",
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    """
    Setup Apache Airflow directly with Pulumi
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        environment_name: Name of the environment (development, production, etc.)
        namespace: Namespace to install Airflow
        airflow_version: Version of Airflow to install
        depends_on: Dependencies for the resources
        
    Returns:
        Dictionary of created resources
    """
    
    # Create Airflow namespace
    ns = k8s.core.v1.Namespace(
        f"{environment_name}-airflow-ns",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name=namespace
        ),
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=depends_on or []
        )
    )
    
    # Install Airflow using Helm
    airflow_chart = k8s.helm.v3.Release(
        f"{environment_name}-airflow",
        chart="airflow",
        version=airflow_version,
        repository_opts=k8s.helm.v3.RepositoryOptsArgs(
            repo="https://airflow.apache.org"
        ),
        namespace=namespace,
        values={
            "airflowVersion": airflow_version,
            "executor": "CeleryExecutor",
            "defaultAirflowTag": f"{airflow_version}",
            "webserver": {
                "service": {
                    "type": "ClusterIP"
                },
                "resources": {
                    "limits": {
                        "cpu": "1000m",
                        "memory": "1Gi"
                    },
                    "requests": {
                        "cpu": "500m",
                        "memory": "500Mi"
                    }
                }
            },
            "workers": {
                "replicas": 2 if environment_name == "production" else 1,
                "resources": {
                    "limits": {
                        "cpu": "1000m",
                        "memory": "2Gi"
                    },
                    "requests": {
                        "cpu": "500m",
                        "memory": "1Gi"
                    }
                }
            },
            "scheduler": {
                "resources": {
                    "limits": {
                        "cpu": "1000m",
                        "memory": "1Gi"
                    },
                    "requests": {
                        "cpu": "500m",
                        "memory": "500Mi"
                    }
                }
            },
            "redis": {
                "resources": {
                    "limits": {
                        "cpu": "500m",
                        "memory": "512Mi"
                    },
                    "requests": {
                        "cpu": "100m",
                        "memory": "256Mi"
                    }
                }
            },
            "postgresql": {
                "resources": {
                    "limits": {
                        "cpu": "500m",
                        "memory": "512Mi"
                    },
                    "requests": {
                        "cpu": "100m",
                        "memory": "256Mi"
                    }
                }
            },
            "ingress": {
                "enabled": True,
                "web": {
                    "annotations": {
                        "kubernetes.io/ingress.class": "alb",
                        "alb.ingress.kubernetes.io/scheme": "internet-facing",
                        "alb.ingress.kubernetes.io/target-type": "ip",
                        "alb.ingress.kubernetes.io/listen-ports": '[{"HTTP": 80}, {"HTTPS": 443}]',
                        "alb.ingress.kubernetes.io/ssl-redirect": "443",
                        "alb.ingress.kubernetes.io/group.name": f"{environment_name}-airflow",
                        # Get certificate ARN from Pulumi config if available
                        "alb.ingress.kubernetes.io/certificate-arn": config.get("certificate_arn") or ""
                    }
                }
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=[ns]
        )
    )
    
    return {
        "namespace": ns,
        "chart": airflow_chart
    }

def setup_airflow_app(
    k8s_provider,
    argocd_namespace,
    environment_name,
    source_repo_url,
    namespace="airflow",
    airflow_version="2.7.3",
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    # Get certificate ARN if available
    certificate_arn = config.get("certificate_arn") or ""
    """
    Create ArgoCD application for Apache Airflow
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        argocd_namespace: Namespace where ArgoCD is installed
        environment_name: Name of the environment (development, production, etc.)
        source_repo_url: Git repository URL with Helm charts
        namespace: Namespace to install Airflow
        airflow_version: Version of Airflow to install
        depends_on: Dependencies for the resources
        
    Returns:
        The ArgoCD application resource
    """
    
    # Create ArgoCD application for Airflow
    airflow_app = k8s.apiextensions.CustomResource(
        f"{environment_name}-airflow-app",
        api_version="argoproj.io/v1alpha1",
        kind="Application",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="airflow",
            namespace=argocd_namespace
        ),
        spec={
            "project": "default",
            "source": {
                "repoURL": source_repo_url,
                "targetRevision": "HEAD",
                "path": "pulumi/helm-charts/airflow",
                "helm": {
                    "values": f"""
namespace: {namespace}
airflow:
  version: {airflow_version}
  ingress:
    enabled: true
    annotations:
      alb.ingress.kubernetes.io/certificate-arn: {certificate_arn}
  executor: CeleryExecutor
  workers:
    replicas: {2 if environment_name == 'production' else 1}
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
    
    return airflow_app