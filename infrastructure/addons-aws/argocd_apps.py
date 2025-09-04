"""
ArgoCD Applications setup with Pulumi for Multi-Stack Architecture

This module handles the creation of the initial ArgoCD applications
that will be used in GitOps workflow for application deployment.
"""

import pulumi
import pulumi_kubernetes as k8s
import json
import base64
from pulumi import Config

# Setup ArgoCD initial application that follows app-of-apps pattern
def setup_argocd_applications(
    k8s_provider,
    argocd_namespace,
    charts_repo_url,
    environment_name,
    domain="global-sim.app",
    certificate_arn=None,
    depends_on=None
):
    """
    Set up the initial ArgoCD application for the app-of-apps pattern
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        argocd_namespace: ArgoCD namespace name
        charts_repo_url: URL of the Git repository containing Helm charts
        environment_name: Name of the environment (development, production, etc.)
        domain: Base domain for applications
        certificate_arn: AWS ACM certificate ARN for HTTPS
        depends_on: Dependencies for the resource
    
    Returns:
        The ArgoCD application resource
    """
    
    # Create the root application that will manage all other applications
    root_app = k8s.apiextensions.CustomResource(
        "apps-of-apps",
        api_version="argoproj.io/v1alpha1",
        kind="Application",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="apps-of-apps",
            namespace=argocd_namespace
        ),
        spec={
            "project": "default",
            "source": {
                "repoURL": charts_repo_url,
                "targetRevision": "HEAD",
                "path": "pulumi/helm-charts/apps",
                "helm": {
                    "valueFiles": [f"values-{environment_name}.yaml"],
                    "values": json.dumps({
                        "global": {
                            "environment": environment_name,
                            "domain": domain,
                            "certificateArn": certificate_arn or ""
                        },
                        "applications": {
                            "frontend": {
                                "source": {
                                    "repoURL": charts_repo_url
                                }
                            },
                            "backend": {
                                "source": {
                                    "repoURL": charts_repo_url
                                }
                            },
                            "keycloak": {
                                "source": {
                                    "repoURL": charts_repo_url
                                }
                            },
                            "superset": {
                                "source": {
                                    "repoURL": charts_repo_url
                                }
                            },
                            "airflow": {
                                "source": {
                                    "repoURL": charts_repo_url
                                }
                            }
                        }
                    })
                }
            },
            "destination": {
                "server": "https://kubernetes.default.svc",
                "namespace": argocd_namespace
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
        opts=pulumi.ResourceOptions(
            provider=k8s_provider,
            depends_on=depends_on or []
        )
    )
    
    return root_app

# Create environment-specific values file for apps helm chart
def create_environment_values(
    environment_name,
    domain="global-sim.app",
    certificate_arn=None,
    db_host=None,
    keycloak_url=None,
    kafka_brokers=None,
    api_subdomain="api",
    frontend_subdomain="esim",
    auth_subdomain="auth",
    postgres_subdomain="postgres",
    kafka_subdomain="kafka-bootstrap",
    superset_subdomain="superset",
    airflow_subdomain="airflow",
    argocd_subdomain="argocd"
):
    """
    Create the environment-specific values content for the apps Helm chart
    
    Args:
        environment_name: Name of the environment (development, production, etc.)
        domain: Base domain for applications
        certificate_arn: AWS ACM certificate ARN for HTTPS
        db_host: Database host address (fully qualified domain name)
        keycloak_url: Keycloak URL (fully qualified)
        kafka_brokers: Kafka bootstrap servers (fully qualified)
        api_subdomain: Subdomain for API
        frontend_subdomain: Subdomain for frontend
        auth_subdomain: Subdomain for Keycloak
        postgres_subdomain: Subdomain for database
        kafka_subdomain: Subdomain for Kafka
        superset_subdomain: Subdomain for Superset
        airflow_subdomain: Subdomain for Airflow
        argocd_subdomain: Subdomain for ArgoCD
    
    Returns:
        Values file content as string
    """
    
    # If full FQDNs weren't provided, construct them from parts
    if not db_host:
        db_host = f"{postgres_subdomain}.{environment_name}.{domain}"
    
    if not keycloak_url:
        keycloak_url = f"https://{auth_subdomain}.{environment_name}.{domain}"
    
    if not kafka_brokers:
        kafka_brokers = f"{kafka_subdomain}.{environment_name}.{domain}:9092"
    
    values = {
        "global": {
            "environment": environment_name,
            "domain": domain,
            "enableIngress": True,
            "certificateArn": certificate_arn or "",
            "imageCredentials": {
                "registry": "ghcr.io",
                "secretName": "ghcr-secret"
            }
        },
        "applications": {
            "frontend": {
                "enabled": True,
                "values": {
                    "ingress": {
                        "hostname": f"{frontend_subdomain}.{environment_name}.{domain}",
                        "certificateArn": certificate_arn or ""
                    },
                    "env": [
                        {
                            "name": "API_URL",
                            "value": f"https://{api_subdomain}.{environment_name}.{domain}"
                        },
                        {
                            "name": "KEYCLOAK_URL",
                            "value": keycloak_url or f"https://{auth_subdomain}.{environment_name}.{domain}"
                        }
                    ]
                }
            },
            "backend": {
                "enabled": True,
                "values": {
                    "ingress": {
                        "hostname": f"{api_subdomain}.{environment_name}.{domain}",
                        "certificateArn": certificate_arn or ""
                    },
                    "config": {
                        "database": {
                            "host": db_host or f"{postgres_subdomain}.{environment_name}.{domain}",
                            "port": 5432,
                            "name": "esimdb"
                        },
                        "keycloak": {
                            "url": keycloak_url or f"https://{auth_subdomain}.{environment_name}.{domain}",
                            "realm": "esim"
                        },
                        "kafka": {
                            "bootstrapServers": kafka_brokers or f"{kafka_subdomain}.{environment_name}.{domain}:9092",
                            "securityProtocol": "SASL_SSL",
                            "saslMechanism": "SCRAM-SHA-512"
                        }
                    }
                }
            },
            "keycloak": {
                "enabled": True,
                "values": {
                    "ingress": {
                        "hostname": f"{auth_subdomain}.{environment_name}.{domain}",
                        "certificateArn": certificate_arn or ""
                    }
                }
            },
            "superset": {
                "enabled": True,
                "values": {
                    "ingress": {
                        "hostname": f"{superset_subdomain}.{environment_name}.{domain}",
                        "certificateArn": certificate_arn or ""
                    }
                }
            },
            "airflow": {
                "enabled": True,
                "values": {
                    "ingress": {
                        "hostname": f"{airflow_subdomain}.{environment_name}.{domain}",
                        "certificateArn": certificate_arn or ""
                    }
                }
            }
        }
    }
    
    # Convert to YAML
    import yaml
    return yaml.dump(values, default_flow_style=False)
