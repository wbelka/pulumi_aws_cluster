"""
Strimzi (Kafka) configuration for ArgoCD Applications

This module handles the configuration of Strimzi operator and Kafka clusters
for deployment through ArgoCD.
"""

import pulumi
import pulumi_kubernetes as k8s
from pulumi import ResourceOptions

def setup_strimzi(
    k8s_provider,
    environment_name,
    namespace="kafka",
    kafka_version="3.8.0",
    kafka_replicas=1,
    zookeeper_replicas=1,
    kafka_storage_size="10Gi",
    zookeeper_storage_size="10Gi",
    replication_factor=1,
    min_insync_replicas=1,
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    """
    Setup Strimzi operator and create a Kafka cluster
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        environment_name: Name of the environment (development, production, etc.)
        namespace: Namespace to install Strimzi and Kafka
        kafka_version: Version of Kafka to install
        kafka_replicas: Number of Kafka broker replicas
        zookeeper_replicas: Number of Zookeeper replicas
        kafka_storage_size: Size of Kafka persistent storage
        zookeeper_storage_size: Size of Zookeeper persistent storage
        replication_factor: Replication factor for Kafka topics
        min_insync_replicas: Minimum in-sync replicas
        depends_on: Dependencies for the resources
        
    Returns:
        Dictionary of created resources
    """
    
    # Create namespace if needed
    ns = k8s.core.v1.Namespace(
        f"{environment_name}-kafka-ns",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name=namespace
        ),
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=depends_on or []
        )
    )
    
    # Install Strimzi operator using Helm
    strimzi_operator = k8s.helm.v3.Release(
        f"{environment_name}-strimzi-operator",
        chart="strimzi-kafka-operator",
        repository_opts=k8s.helm.v3.RepositoryOptsArgs(
            repo="https://strimzi.io/charts/"
        ),
        name="strimzi-operator",
        namespace=namespace,
        values={
            "watchNamespaces": [namespace],
            "resources": {
                "requests": {
                    "memory": "256Mi",
                    "cpu": "100m"
                },
                "limits": {
                    "memory": "512Mi",
                    "cpu": "200m"
                }
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=[ns]
        )
    )
    
    # Create Kafka cluster CRD
    kafka_cluster = k8s.apiextensions.CustomResource(
        f"{environment_name}-kafka-cluster",
        api_version="kafka.strimzi.io/v1beta2",
        kind="Kafka",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name=f"kafka-{environment_name}",
            namespace=namespace
        ),
        spec={
            "kafka": {
                "version": kafka_version,
                "replicas": kafka_replicas,
                "config": {
                    "auto.create.topics.enable": "true",
                    "offsets.topic.replication.factor": replication_factor,
                    "transaction.state.log.replication.factor": replication_factor,
                    "transaction.state.log.min.isr": min_insync_replicas,
                    "default.replication.factor": replication_factor,
                    "min.insync.replicas": min_insync_replicas
                },
                "storage": {
                    "type": "persistent-claim",
                    "size": kafka_storage_size,
                    "deleteClaim": False
                },
                "listeners": [
                    {
                        "name": "plain",
                        "port": 9092,
                        "type": "internal",
                        "tls": False
                    },
                    {
                        "name": "tls",
                        "port": 9093,
                        "type": "internal",
                        "tls": True
                    },
                    {
                        "name": "external",
                        "port": 9094,
                        "type": "loadbalancer",
                        "tls": False,
                        "annotations": {
                            "alb.ingress.kubernetes.io/scheme": "internet-facing",
                            "alb.ingress.kubernetes.io/target-type": "ip",
                            "alb.ingress.kubernetes.io/listen-ports": '[{"HTTP": 80}, {"HTTPS": 443}]',
                            "alb.ingress.kubernetes.io/ssl-redirect": "443",
                            "alb.ingress.kubernetes.io/group.name": f"{environment_name}-kafka",
                            "alb.ingress.kubernetes.io/certificate-arn": config.get("certificate_arn") or ""
                        }
                    }
                ],
                "resources": {
                    "requests": {
                        "memory": "512Mi",
                        "cpu": "500m"
                    },
                    "limits": {
                        "memory": "1Gi",
                        "cpu": "1"
                    }
                }
            },
            "zookeeper": {
                "replicas": zookeeper_replicas,
                "storage": {
                    "type": "persistent-claim",
                    "size": zookeeper_storage_size,
                    "deleteClaim": False
                },
                "resources": {
                    "requests": {
                        "memory": "256Mi",
                        "cpu": "250m"
                    },
                    "limits": {
                        "memory": "512Mi",
                        "cpu": "500m"
                    }
                }
            },
            "entityOperator": {
                "topicOperator": {},
                "userOperator": {}
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=[strimzi_operator]
        )
    )
    
    # Create a default Kafka user
    kafka_user = k8s.apiextensions.CustomResource(
        f"{environment_name}-kafka-user",
        api_version="kafka.strimzi.io/v1beta2",
        kind="KafkaUser",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="app-user",
            namespace=namespace,
            labels={
                "strimzi.io/cluster": f"kafka-{environment_name}"
            }
        ),
        spec={
            "authentication": {
                "type": "scram-sha-512"
            }
        },
        opts=ResourceOptions(
            provider=k8s_provider,
            depends_on=[kafka_cluster]
        )
    )
    
    # Return all resources
    return {
        "namespace": ns,
        "operator": strimzi_operator,
        "cluster": kafka_cluster,
        "user": kafka_user
    }

def setup_strimzi_apps(
    k8s_provider,
    argocd_namespace,
    environment_name,
    source_repo_url,
    namespace="kafka",
    kafka_version="3.8.0",
    kafka_replicas=1,
    zookeeper_replicas=1,
    replication_factor=1,
    min_insync_replicas=1,
    depends_on=None
):
    # Load configuration
    config = pulumi.Config("addons")
    # Get certificate ARN if available
    certificate_arn = config.get("certificate_arn") or ""
    """
    Create ArgoCD application for Strimzi and Kafka
    
    Args:
        k8s_provider: Kubernetes provider for the cluster
        argocd_namespace: Namespace where ArgoCD is installed
        environment_name: Name of the environment (development, production, etc.)
        source_repo_url: Git repository URL with Helm charts
        namespace: Namespace to install Strimzi and Kafka
        kafka_version: Version of Kafka to install
        kafka_replicas: Number of Kafka broker replicas
        zookeeper_replicas: Number of Zookeeper replicas
        replication_factor: Replication factor for Kafka topics
        min_insync_replicas: Minimum in-sync replicas
        depends_on: Dependencies for the resources
        
    Returns:
        The ArgoCD application resource
    """
    
    # Create ArgoCD application for Strimzi
    strimzi_app = k8s.apiextensions.CustomResource(
        f"{environment_name}-strimzi-app",
        api_version="argoproj.io/v1alpha1",
        kind="Application",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="strimzi-kafka",
            namespace=argocd_namespace
        ),
        spec={
            "project": "default",
            "source": {
                "repoURL": source_repo_url,
                "targetRevision": "HEAD",
                "path": "pulumi/helm-charts/strimzi",
                "helm": {
                    "values": f"""
namespace: {namespace}
kafka:
  version: {kafka_version}
  replicas: {kafka_replicas}
  zookeeperReplicas: {zookeeper_replicas}
  replicationFactor: {replication_factor}
  minInsyncReplicas: {min_insync_replicas}
  ingress:
    enabled: true
    annotations:
      alb.ingress.kubernetes.io/certificate-arn: {certificate_arn}
  config:
    autoCreateTopicsEnable: true
    defaultReplicationFactor: {replication_factor}
    minInsyncReplicas: {min_insync_replicas}
    offsets.topic.replication.factor: {replication_factor}
    transaction.state.log.replication.factor: {replication_factor}
    transaction.state.log.min.isr: {min_insync_replicas}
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
    
    return strimzi_app