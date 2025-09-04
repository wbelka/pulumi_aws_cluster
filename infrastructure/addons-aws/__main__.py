"""
Addons AWS Stack for Pulumi Multi-Stack Architecture

This stack manages AWS EKS cluster addons:
- AWS Load Balancer Controller
- EBS CSI Driver
- External DNS
- Secrets Manager CSI Driver
- Container registry secrets
- EKS user management
- ArgoCD for GitOps
"""

import pulumi
import pulumi_aws as aws
import pulumi_kubernetes as k8s
import json
import base64
import hashlib
import os
from pulumi import Config

# Import local modules
# ArgoCD apps module is deprecated and no longer used
from strimzi import setup_strimzi  # setup_strimzi_apps no longer used (ArgoCD deprecated)
from airflow import setup_airflow  # setup_airflow_app no longer used (ArgoCD deprecated)
from keycloak import setup_keycloak  # setup_keycloak_app no longer used (ArgoCD deprecated)
from superset import setup_superset  # setup_superset_app no longer used (ArgoCD deprecated)
from update_helm_dependencies import update_helm_dependencies, add_helm_repos

# Load configuration
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Check if we're in destroy mode based on environment variable
# We'll use this to allow the destroy operation to succeed even if configs are missing
is_destroy_mode = os.environ.get("PULUMI_DESTROY_MODE", "false").lower() == "true"

# For GitHub Actions, we recommend setting this environment variable in the workflow
# env:
#   PULUMI_DESTROY_MODE: "true"

# Get inputs from previous stacks
inputs_config = Config("inputs")

# Enhanced hierarchical approach to get real values from various sources before falling back to dummy values
# Starting with inputs from previous stacks
vpc_id = inputs_config.get("vpc_id")
cluster_name = inputs_config.get("cluster_name")
kubeconfig = inputs_config.get("kubeconfig")

# Log the initial values found
pulumi.log.info(f"Initial values from inputs: vpc_id={vpc_id}, cluster_name={cluster_name}, kubeconfig={'found' if kubeconfig else 'not found'}")

# Try to get values from stack configuration in multiple ways
if not vpc_id:
    network_config = config.get_object("network") or {}
    vpc_id = network_config.get("vpc_id")
    if vpc_id:
        pulumi.log.info(f"Found vpc_id in network config: {vpc_id}")

# Enhanced search logic for cluster_name with extensive logging
if not cluster_name:
    # Check 1: Look in compute section of config
    compute_config = config.get_object("compute") or {}
    cluster_name = compute_config.get("cluster_name")
    if cluster_name:
        pulumi.log.info(f"Found cluster name in compute config object: {cluster_name}")
    
    # Check 2: Try as a direct key in compute namespace
    if not cluster_name:
        compute_config = Config("compute")
        try:
            cluster_name = compute_config.get("cluster_name")
            if cluster_name:
                pulumi.log.info(f"Found cluster name in compute namespace: {cluster_name}")
        except Exception as e:
            pulumi.log.warn(f"Error checking compute namespace: {str(e)}")
    
    # Check 3: Check in root config
    if not cluster_name:
        try:
            cluster_name = config.get("cluster_name")
            if cluster_name:
                pulumi.log.info(f"Found cluster name in root config: {cluster_name}")
        except Exception as e:
            pulumi.log.warn(f"Error checking root config: {str(e)}")

    # Check 4: Try explicit namespaces with both formats (compute:cluster_name and compute.cluster_name)
    if not cluster_name:
        try:
            # Try with colon separator format
            cluster_name = config.get("compute:cluster_name")
            if cluster_name:
                pulumi.log.info(f"Found cluster name with compute:cluster_name: {cluster_name}")
        except Exception as e:
            pulumi.log.warn(f"Error checking compute:cluster_name: {str(e)}")
            
    if not cluster_name:
        try:
            # Try with dot notation format
            cluster_name = config.get("compute.cluster_name")
            if cluster_name:
                pulumi.log.info(f"Found cluster name with compute.cluster_name: {cluster_name}")
        except Exception as e:
            pulumi.log.warn(f"Error checking compute.cluster_name: {str(e)}")

# AWS-specific configuration (moved up for kubeconfig generation)
aws_config = Config("aws")

# Enhanced region detection with fallbacks
try:
    region = aws_config.get("region")
    if region:
        pulumi.log.info(f"Found region in AWS config: {region}")
    else:
        # Try alternate sources for region
        try:
            region = config.get("region")
            if region:
                pulumi.log.info(f"Found region in root config: {region}")
        except Exception as e:
            pulumi.log.warn(f"Error checking root config for region: {str(e)}")
            
        # If still not found, check for a region in cloud_specific.aws.region
        if not region:
            try:
                cloud_specific = config.get_object("cloud_specific") or {}
                aws_specific = cloud_specific.get("aws", {})
                region = aws_specific.get("region")
                if region:
                    pulumi.log.info(f"Found region in cloud_specific.aws config: {region}")
            except Exception as e:
                pulumi.log.warn(f"Error checking cloud_specific config for region: {str(e)}")
except Exception as e:
    pulumi.log.warn(f"Error getting AWS region from config: {str(e)}")
    region = None  # Will be set later based on destroy mode

# Try to get kubeconfig from environment or other sources
if not kubeconfig:
    # Enhanced AWS CLI discovery that works in both normal and destroy modes
    try:
        import subprocess
        import json
        region = aws_config.get("region") or "us-east-1"

        # If cluster_name is not known, try to find it from AWS
        if not cluster_name:
            pulumi.log.info(f"Cluster name not found from config, attempting to discover from AWS in region {region}")
            try:
                # List all available clusters and pick a suitable one
                list_clusters_result = subprocess.run(
                    ["aws", "eks", "list-clusters", "--region", region],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False
                )
                
                if list_clusters_result.returncode == 0:
                    clusters_data = json.loads(list_clusters_result.stdout)
                    clusters = clusters_data.get("clusters", [])
                    
                    if clusters:
                        # Look for cluster with environment_name in it first
                        matching_clusters = [c for c in clusters if environment_name in c]
                        if matching_clusters:
                            cluster_name = matching_clusters[0]
                            pulumi.log.info(f"Found cluster matching environment {environment_name}: {cluster_name}")
                        else:
                            # If no matching cluster, use the first one
                            cluster_name = clusters[0]
                            pulumi.log.info(f"Using first available cluster: {cluster_name}")
                    else:
                        pulumi.log.info("No EKS clusters found in current AWS account")
            except Exception as e:
                pulumi.log.warn(f"Error listing EKS clusters: {str(e)}")
                
        # Now try to get kubeconfig if we have a cluster name
        if cluster_name:
            pulumi.log.info(f"Attempting to get kubeconfig from AWS CLI for cluster: {cluster_name}")
            result = subprocess.run(
                ["aws", "eks", "get-cluster", "--name", cluster_name, "--region", region],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False
            )
            if result.returncode == 0:
                pulumi.log.info("Successfully found EKS cluster, retrieving kubeconfig")
                # Use the found cluster to generate kubeconfig
                kubeconfig_result = subprocess.run(
                    ["aws", "eks", "update-kubeconfig", "--name", cluster_name, "--region", region, "--dry-run"],
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False
                )
                if kubeconfig_result.returncode == 0:
                    kubeconfig = kubeconfig_result.stdout
                    pulumi.log.info("Successfully generated kubeconfig from AWS CLI")
                else:
                    pulumi.log.warn(f"Failed to generate kubeconfig: {kubeconfig_result.stderr}")
            else:
                pulumi.log.warn(f"Cluster {cluster_name} not found: {result.stderr}")
    except Exception as e:
        pulumi.log.warn(f"Error in AWS CLI cluster discovery: {str(e)}")

# Final decision on values to use, with enhanced logging
if is_destroy_mode:
    # In destroy mode, use real values when available, but fall back to dummy values if needed
    # Log all the places we've checked to help diagnose configuration issues
    if not vpc_id:
        pulumi.log.warn("⚠️ No vpc_id found in any configuration source during destroy mode")
        pulumi.log.info("Using dummy vpc_id for destroy mode")
        vpc_id = "vpc-dummy-destroy"
    
    if not cluster_name:
        # Log all the places we checked for clarity
        pulumi.log.warn("⚠️ No cluster_name found in any of these locations:")
        pulumi.log.warn(" - inputs.cluster_name")
        pulumi.log.warn(" - compute.cluster_name in config object")
        pulumi.log.warn(" - compute:cluster_name direct key")
        pulumi.log.warn(" - cluster_name in root config")
        pulumi.log.warn(" - AWS EKS cluster discovery")
        pulumi.log.info("Using dummy cluster_name for destroy mode")
        cluster_name = "cluster-dummy-destroy"
    
    if not kubeconfig:
        pulumi.log.warn("⚠️ No kubeconfig found in inputs or from AWS CLI during destroy mode")
        pulumi.log.info("Using empty kubeconfig for destroy mode")
        kubeconfig = "{}"
    
    # Try to get account_id from various sources with fallbacks
    account_id = None
    
    # First try from cloud_specific.aws (prioritize this source)
    try:
        # Try direct key format first (how Pulumi typically flattens configs)
        account_id = config.get("cloud_specific.aws.account_id")
        if account_id:
            account_id = str(account_id)  # Convert to string to handle numeric values
            pulumi.log.info(f"Found account_id from flattened config key cloud_specific.aws.account_id: {account_id}")
        else:
            # Then try as nested object
            cloud_specific = config.get_object("cloud_specific") or {}
            aws_specific = cloud_specific.get("aws", {})
            if aws_specific and aws_specific.get("account_id"):
                account_id = str(aws_specific.get("account_id"))  # Convert to string to handle numeric values
                pulumi.log.info(f"Found account_id in cloud_specific.aws nested object: {account_id}")
    except Exception as e:
        pulumi.log.warn(f"Error checking cloud_specific config for account_id: {str(e)}")
    
    # Next try from config directly if not found above
    if not account_id:
        try:
            account_id_from_config = config.get_int("account_id")
            if account_id_from_config:
                account_id = str(account_id_from_config)  # Convert to string for consistency
                pulumi.log.info(f"Found account_id in root config: {account_id}")
        except Exception as e:
            pulumi.log.warn(f"Error getting account_id from root config: {str(e)}")
    
    # If all else fails, use dummy value for destroy mode
    if not account_id:
        pulumi.log.warn("⚠️ No account_id found in any configuration source during destroy mode")
        pulumi.log.info("Using dummy account_id (375693182642) for destroy mode")
        account_id = "375693182642"  # Using the specific account ID from logs
else:
    # Normal operation mode - require all inputs
    if not vpc_id:
        pulumi.log.info("Requiring vpc_id from inputs")
        vpc_id = inputs_config.require("vpc_id")
    if not cluster_name:
        pulumi.log.info("Requiring cluster_name from inputs")
        cluster_name = inputs_config.require("cluster_name")
    if not kubeconfig:
        pulumi.log.info("Requiring kubeconfig from inputs")
        kubeconfig = inputs_config.require("kubeconfig")
    
    # For account_id in normal mode, we need to properly handle cloud_specific.aws.account_id
    account_id = None
    # First try from cloud_specific.aws config
    try:
        # Try direct key format first (how Pulumi typically flattens configs)
        account_id = config.get("cloud_specific.aws.account_id")
        if account_id:
            account_id = str(account_id)  # Convert to string to handle numeric values
            pulumi.log.info(f"Found account_id from flattened config key cloud_specific.aws.account_id: {account_id}")
        else:
            # Then try as nested object
            cloud_specific = config.get_object("cloud_specific") or {}
            aws_specific = cloud_specific.get("aws", {})
            if aws_specific and aws_specific.get("account_id"):
                account_id = str(aws_specific.get("account_id"))  # Convert to string to handle numeric values
                pulumi.log.info(f"Found account_id in cloud_specific.aws nested object: {account_id}")
    except Exception as e:
        pulumi.log.warn(f"Error checking cloud_specific config for account_id: {str(e)}")
    
    # Next try from config directly if not found above
    if not account_id:
        try:
            account_id_from_config = config.get_int("account_id")
            if account_id_from_config:
                account_id = str(account_id_from_config)
                pulumi.log.info(f"Found account_id in root config: {account_id}")
        except Exception as e:
            pulumi.log.warn(f"Error getting account_id from root config: {str(e)}")
    
    # Use a fallback in normal mode too, since this is important for aws-auth ConfigMap
    if not account_id:
        pulumi.log.warn("⚠️ No account_id found in normal mode, using fallback value")
        account_id = "375693182642"  # Using the specific account ID from logs
        pulumi.log.info(f"Using fallback AWS account ID: {account_id}")

# Handle region in destroy mode if still not found
if is_destroy_mode and not region:
    pulumi.log.warn("⚠️ No AWS region found in any configuration source during destroy mode")
    pulumi.log.info("Using fallback region 'us-east-1' for destroy mode")
    region = "us-east-1"
elif not is_destroy_mode and not region:
    pulumi.log.warn("No AWS region found in normal mode - may cause issues")
    region = aws_config.require("region")  # Will raise error appropriately in normal mode

# Log final values for diagnostic purposes
pulumi.log.info("=== FINAL VALUES BEING USED ===")
pulumi.log.info(f"vpc_id: {vpc_id}")
pulumi.log.info(f"cluster_name: {cluster_name}")
pulumi.log.info(f"kubeconfig: {'provided' if kubeconfig else 'empty'}")
pulumi.log.info(f"account_id: {account_id}")
pulumi.log.info(f"region: {region}")  # Added region to logging
pulumi.log.info(f"is_destroy_mode: {is_destroy_mode}")
pulumi.log.info("===============================")

# DNS and domain settings with enhanced fallbacks
domain = config.get("domain") or "global-sim.app"  # Base domain

# Enhanced route53_zone_id detection with fallbacks
route53_zone_id = config.get("route53_zone_id")
if not route53_zone_id:
    # Try to get from general.domains or general.route53_zone_id
    try:
        general_config = config.get_object("general") or {}
        route53_zone_id = general_config.get("route53_zone_id")
        if route53_zone_id:
            pulumi.log.info(f"Found route53_zone_id in general config: {route53_zone_id}")
    except Exception as e:
        pulumi.log.warn(f"Error checking general config for route53_zone_id: {str(e)}")

# Enhanced certificate_arn detection with fallbacks
certificate_arn = config.get("certificate_arn")
if not certificate_arn:
    # Try to get from general config
    try:
        general_config = config.get_object("general") or {}
        certificate_arn = general_config.get("certificate_arn")
        if certificate_arn:
            pulumi.log.info(f"Found certificate_arn in general config: {certificate_arn}")
    except Exception as e:
        pulumi.log.warn(f"Error checking general config for certificate_arn: {str(e)}")

# Log these important values
pulumi.log.info(f"Using domain: {domain}")
pulumi.log.info(f"Using route53_zone_id: {route53_zone_id or 'not set'}")  
pulumi.log.info(f"Using certificate_arn: {certificate_arn or 'not set'}")

# Get subdomain names from configuration (or use defaults if not provided)
domains_config = config.get_object("domains") or {}
api_subdomain = domains_config.get("api", "api")
frontend_subdomain = domains_config.get("frontend", "esim")
auth_subdomain = domains_config.get("auth", "auth")
postgres_subdomain = domains_config.get("postgres", "postgres")
kafka_subdomain = domains_config.get("kafka", "kafka-bootstrap")
superset_subdomain = domains_config.get("superset", "superset")
airflow_subdomain = domains_config.get("airflow", "airflow")
argocd_subdomain = domains_config.get("argocd", "argocd")

# Build fully qualified domain names
db_host = f"{postgres_subdomain}.{environment_name}.{domain}"
keycloak_url = f"https://{auth_subdomain}.{environment_name}.{domain}"
kafka_brokers = f"{kafka_subdomain}.{environment_name}.{domain}:9092"

# VCS/CodeCommit is deprecated and no longer used
has_vcs_outputs = False  # Force to False since VCS is deprecated
argocd_codecommit_role_arn = None
charts_repo_clone_url_http = None

# Specific addon configuration
ghcr_namespace = config.get("ghcr_namespace") or "default"
ghcr_secret_name = config.get("ghcr_secret_name") or "ghcr-secret"
ghcr_auth_value = config.get("ghcr_auth_value")
ebs_csi_driver_enabled = config.get_bool("ebs_csi_driver_enabled") or True
aws_lb_controller_enabled = config.get_bool("aws_lb_controller_enabled") or True
external_dns_enabled = config.get_bool("external_dns_enabled") or False
secrets_manager_enabled = config.get_bool("secrets_manager_enabled") or False
# ArgoCD is deprecated and no longer supported
argocd_enabled = False  # Force disable regardless of configuration
argocd_admin_password = None
argocd_apps_enabled = False  # Force disable regardless of configuration

# Component configuration
kafka_enabled = config.get_bool("kafka_enabled") or False
strimzi_enabled = config.get_bool("strimzi_enabled") or False
airflow_enabled = config.get_bool("airflow_enabled") or False
keycloak_enabled = config.get_bool("keycloak_enabled") or False
superset_enabled = config.get_bool("superset_enabled") or False

# Component versions
kafka_version = config.get("kafka_version") or "3.8.0"
kafka_replication_factor = config.get_int("kafka_replication_factor") or 1
kafka_min_insync_replicas = config.get_int("kafka_min_insync_replicas") or 1
kafka_num_partitions = config.get_int("kafka_num_partitions") or 3
kafka_retention_hours = config.get_int("kafka_retention_hours") or 24
airflow_version = config.get("airflow_version") or "2.7.3"
keycloak_version = config.get("keycloak_version") or "22.0.4"
superset_version = config.get("superset_version") or "3.0.2"

# Load EKS user configuration - simplified to usernames only
eks_usernames = config.get_object("eks_usernames") or []

# Get region from AWS config (already initialized and set above with fallbacks)
# No need to require it again, as we've already handled it with proper fallback mechanisms

# Create Kubernetes provider
k8s_provider = k8s.Provider(
    f"{environment_name}-k8s-provider",
    kubeconfig=kubeconfig
)

# Setup outputs
addon_outputs = {}

# Add EKS users to aws-auth ConfigMap
if eks_usernames:
    # Log all available config keys for debugging
    pulumi.log.info("=== AVAILABLE CONFIG KEYS ===")
    available_keys = []
    try:
        import subprocess
        result = subprocess.run(["pulumi", "config", "--show-secrets"], 
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if result.returncode == 0:
            pulumi.log.info(f"Config keys: {result.stdout}")
    except Exception as e:
        pulumi.log.warn(f"Could not list config keys: {str(e)}")
        
    # Ensure we have a valid account_id - check ALL possible formats
    try:
        # Try direct config key (multiple formats)
        for key_format in [
            "cloud_specific.aws.account_id",  # Nested path format 
            "aws_account_id",                 # Direct simplified key (added by setup_config.py)
            "account_id",                     # Direct key
            "aws:account_id"                  # AWS namespace
        ]:
            try:
                config_value = config.get(key_format)
                if config_value:
                    account_id = str(config_value)
                    pulumi.log.info(f"Found account_id from config key '{key_format}': {account_id}")
                    break
            except Exception as inner_e:
                pulumi.log.debug(f"No account_id at key '{key_format}': {str(inner_e)}")
        
        # If still not found, try as a nested object
        if not account_id:
            cloud_specific = config.get_object("cloud_specific") or {}
            aws_specific = cloud_specific.get("aws", {})
            if aws_specific and aws_specific.get("account_id"):
                account_id = str(aws_specific.get("account_id"))
                pulumi.log.info(f"Found account_id in cloud_specific.aws nested object: {account_id}")
    except Exception as e:
        pulumi.log.warn(f"Error retrieving AWS account ID from config: {str(e)}")
    
    # Verify account_id is valid
    if not account_id:
        pulumi.log.warn("⚠️ No valid AWS account ID found for aws-auth ConfigMap")
        account_id = "375693182642"  # Fallback to the account ID from the existing ConfigMap
        pulumi.log.info(f"Using fallback AWS account ID: {account_id}")
    
    # Build the aws-auth ConfigMap data
    aws_auth_configmap = k8s.core.v1.ConfigMap(
        "aws-auth",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name="aws-auth",
            namespace="kube-system"
        ),
        data={
            "mapUsers": json.dumps([
                {
                    "userarn": f"arn:aws:iam::{account_id}:user/{username}",
                    "username": username,
                    "groups": ["system:masters"]
                } for username in eks_usernames
            ])
        },
        opts=pulumi.ResourceOptions(provider=k8s_provider)
    )
    
    addon_outputs["eks_users_configured"] = True

# Deploy AWS EBS CSI Driver
if ebs_csi_driver_enabled:
    # Skip EBS CSI Driver installation if we're using a dummy cluster name in destroy mode
    if cluster_name == "cluster-dummy-destroy" and is_destroy_mode:
        pulumi.log.warn("⚠️ Skipping EBS CSI Driver installation in destroy mode with dummy cluster name")
        # Set dummy values to allow resources to be created/deleted properly
        oidc_arn = pulumi.Output.from_input("dummy-arn")
        oidc_url = pulumi.Output.from_input("https://dummy-oidc-url.example.com")
        addon_outputs["ebs_csi_driver_installed"] = False
        addon_outputs["ebs_csi_driver_skipped_in_destroy_mode"] = True
    else:
        # Create a new OIDC Provider instead of trying to get an existing one
        try:
            # Get cluster identity to extract the correct OIDC issuer URL
            try:
                # Try to get OIDC issuer URL from inputs config first
                oidc_issuer_url = inputs_config.get("cluster_oidc_issuer_url")
                if not oidc_issuer_url:
                    # Get cluster info to extract OIDC issuer URL
                    pulumi.log.info(f"Looking up EKS cluster details for {cluster_name}")
                    # Use AWS CLI to get the OIDC issuer URL
                    import subprocess
                    import json
                    result = subprocess.run(
                        ["aws", "eks", "describe-cluster", "--name", cluster_name, "--region", region],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False
                    )
                    if result.returncode == 0:
                        cluster_data = json.loads(result.stdout)
                        oidc_issuer_url = cluster_data.get("cluster", {}).get("identity", {}).get("oidc", {}).get("issuer")
                        if not oidc_issuer_url:
                            raise ValueError("OIDC issuer URL not found in cluster data")
                    else:
                        raise ValueError(f"Failed to describe cluster: {result.stderr}")
                
                # Clean up the URL if needed (remove https:// prefix)
                if oidc_issuer_url.startswith("https://"):
                    oidc_provider_url = oidc_issuer_url
                else:
                    oidc_provider_url = f"https://{oidc_issuer_url}"
            except Exception as e:
                # Fallback to constructing URL manually if lookup fails - but only in normal mode
                pulumi.log.warn(f"Failed to get OIDC issuer URL from cluster: {str(e)}")
                
                if is_destroy_mode:
                    pulumi.log.warn("⚠️ Cannot get OIDC issuer URL in destroy mode - this is expected")
                    # Use a fallback URL based on region and cluster name (but log it clearly)
                    cluster_id = cluster_name
                    oidc_provider_url = f"https://oidc.eks.{region}.amazonaws.com/id/{cluster_id}"
                    pulumi.log.info(f"Using fallback OIDC Provider URL for destroy mode: {oidc_provider_url}")
                else:
                    # Only construct URL in normal mode
                    cluster_id = cluster_name
                    oidc_provider_url = f"https://oidc.eks.{region}.amazonaws.com/id/{cluster_id}"
                
            pulumi.log.info(f"Creating OIDC Provider with URL: {oidc_provider_url}")
            
            # Create the OIDC provider
            oidc_provider = aws.iam.OpenIdConnectProvider(
                f"{environment_name}-eks-oidc",
                url=oidc_provider_url,
                client_id_lists=["sts.amazonaws.com"],
                # Use current AWS thumbprint for EKS OIDC
                thumbprint_lists=["6ffd93bfc59b9ab2098a0e4937da24cd7f6775df"]
            )
        except Exception as e:
            if is_destroy_mode:
                pulumi.log.warn(f"Failed to create OIDC provider in destroy mode (this might be expected): {str(e)}")
                # Provide dummy values that can be used during destroy
                oidc_arn = pulumi.Output.from_input("dummy-arn")
                oidc_url = pulumi.Output.from_input("https://dummy-oidc-url.example.com")
            else:
                pulumi.log.error(f"Failed to create OIDC provider in normal mode: {str(e)}")
                raise
        
        if not 'oidc_arn' in locals() or not 'oidc_url' in locals():
            # These variables should be set by now, but if not (possibly due to an early return),
            # we'll set them from the oidc_provider output
            oidc_arn = oidc_provider.arn
            oidc_url = oidc_provider.url
    
    # Using unique names for service accounts to avoid conflicts with existing resources
    # This approach is better than trying to delete existing resources because:
    # 1. It avoids race conditions between delete and create operations
    # 2. It allows for easier rollback if needed
    # 3. It preserves history and avoids disruption to running services
    pulumi.log.info("Using unique service account names to avoid conflicts with existing resources")
    
    # Generate unique service account names to avoid conflicts
    ebs_csi_sa_name = f"ebs-csi-controller-sa-{environment_name}"

    # Create IAM role for EBS CSI Driver
    ebs_csi_role = aws.iam.Role(
        f"{environment_name}-ebs-csi-role",
        assume_role_policy=pulumi.Output.all(oidc_url, oidc_arn).apply(
            lambda args: json.dumps({
                "Version": "2012-10-17",
                "Statement": [
                    {
                        "Effect": "Allow",
                        "Principal": {
                            "Federated": args[1]
                        },
                        "Action": "sts:AssumeRoleWithWebIdentity",
                        "Condition": {
                            "StringEquals": {
                                f"{args[0].replace('https://', '')}:sub": f"system:serviceaccount:kube-system:{ebs_csi_sa_name}"
                            }
                        }
                    }
                ]
            })
        )
    )
    
    # Attach EBS CSI Policy to role
    ebs_csi_policy_attachment = aws.iam.RolePolicyAttachment(
        f"{environment_name}-ebs-csi-policy-attachment",
        role=ebs_csi_role.name,
        policy_arn="arn:aws:iam::aws:policy/service-role/AmazonEBSCSIDriverPolicy"
    )
    
    # Install EBS CSI Driver using Helm with unique service account name
    ebs_csi_chart = k8s.helm.v3.Release(
        "aws-ebs-csi-driver",
        chart="aws-ebs-csi-driver",
        version="2.11.1",
        repository_opts=k8s.helm.v3.RepositoryOptsArgs(
            repo="https://kubernetes-sigs.github.io/aws-ebs-csi-driver"
        ),
        namespace="kube-system",
        values={
            "controller": {
                "serviceAccount": {
                    "create": True,
                    "name": ebs_csi_sa_name,
                    "annotations": {
                        "eks.amazonaws.com/role-arn": ebs_csi_role.arn
                    }
                }
            }
        },
        opts=pulumi.ResourceOptions(
            provider=k8s_provider
        )
    )
    
    addon_outputs["ebs_csi_role_arn"] = ebs_csi_role.arn
    addon_outputs["ebs_csi_driver_installed"] = True

# Deploy AWS Load Balancer Controller
if aws_lb_controller_enabled:
    # Skip AWS LB Controller installation if we're using a dummy cluster name in destroy mode
    if cluster_name == "cluster-dummy-destroy" and is_destroy_mode:
        pulumi.log.warn("⚠️ Skipping AWS Load Balancer Controller installation in destroy mode with dummy cluster name")
        addon_outputs["aws_lb_controller_installed"] = False
        addon_outputs["aws_lb_controller_skipped_in_destroy_mode"] = True
    else:
        # Generate unique service account name to avoid conflicts
        lb_controller_sa_name = f"aws-lb-controller-{environment_name}"
        
        # Create IAM role for AWS Load Balancer Controller
        lb_controller_role = aws.iam.Role(
            f"{environment_name}-lb-controller-role",
            assume_role_policy=pulumi.Output.all(oidc_url, oidc_arn).apply(
                lambda args: json.dumps({
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {
                                "Federated": args[1]
                            },
                            "Action": "sts:AssumeRoleWithWebIdentity",
                            "Condition": {
                                "StringEquals": {
                                    f"{args[0].replace('https://', '')}:sub": f"system:serviceaccount:kube-system:{lb_controller_sa_name}"
                                }
                            }
                        }
                    ]
                })
            )
        )
    
    if not cluster_name == "cluster-dummy-destroy" or not is_destroy_mode:
        # Only run this block if we're not in destroy mode with a dummy cluster name
        # Create policy for AWS Load Balancer Controller - using a simplified approach
        # Use a clean, simplified policy format for AWS Load Balancer Controller
        lb_controller_policy_json = """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "iam:CreateServiceLinkedRole",
        "ec2:DescribeAccountAttributes",
        "ec2:DescribeAddresses",
        "ec2:DescribeInternetGateways",
        "ec2:DescribeVpcs",
        "ec2:DescribeSubnets",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeInstances",
        "ec2:DescribeNetworkInterfaces",
        "ec2:DescribeTags",
        "elasticloadbalancing:DescribeLoadBalancers",
        "elasticloadbalancing:DescribeLoadBalancerAttributes",
        "elasticloadbalancing:DescribeListeners",
        "elasticloadbalancing:DescribeListenerCertificates",
        "elasticloadbalancing:DescribeSSLPolicies",
        "elasticloadbalancing:DescribeRules",
        "elasticloadbalancing:DescribeTargetGroups",
        "elasticloadbalancing:DescribeTargetGroupAttributes",
        "elasticloadbalancing:DescribeTargetHealth",
        "elasticloadbalancing:DescribeTags"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "cognito-idp:DescribeUserPoolClient",
        "acm:ListCertificates",
        "acm:DescribeCertificate",
        "iam:ListServerCertificates",
        "iam:GetServerCertificate",
        "wafv2:GetWebACL",
        "wafv2:GetWebACLForResource",
        "wafv2:AssociateWebACL",
        "wafv2:DisassociateWebACL",
        "shield:GetSubscriptionState",
        "shield:DescribeProtection",
        "shield:CreateProtection",
        "shield:DeleteProtection"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ec2:AuthorizeSecurityGroupIngress",
        "ec2:RevokeSecurityGroupIngress",
        "ec2:CreateSecurityGroup",
        "ec2:CreateTags",
        "ec2:DeleteTags",
        "ec2:DeleteSecurityGroup"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "elasticloadbalancing:CreateLoadBalancer",
        "elasticloadbalancing:CreateTargetGroup",
        "elasticloadbalancing:CreateListener",
        "elasticloadbalancing:DeleteListener",
        "elasticloadbalancing:CreateRule",
        "elasticloadbalancing:DeleteRule",
        "elasticloadbalancing:AddTags",
        "elasticloadbalancing:RemoveTags"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "elasticloadbalancing:ModifyLoadBalancerAttributes",
        "elasticloadbalancing:SetIpAddressType",
        "elasticloadbalancing:SetSecurityGroups",
        "elasticloadbalancing:SetSubnets",
        "elasticloadbalancing:DeleteLoadBalancer",
        "elasticloadbalancing:ModifyTargetGroup",
        "elasticloadbalancing:ModifyTargetGroupAttributes",
        "elasticloadbalancing:DeleteTargetGroup",
        "elasticloadbalancing:RegisterTargets",
        "elasticloadbalancing:DeregisterTargets",
        "elasticloadbalancing:SetWebAcl",
        "elasticloadbalancing:ModifyListener",
        "elasticloadbalancing:AddListenerCertificates",
        "elasticloadbalancing:RemoveListenerCertificates",
        "elasticloadbalancing:ModifyRule"
      ],
      "Resource": "*"
    }
  ]
}"""
        
        # Create the LB controller policy
        lb_controller_policy = aws.iam.Policy(
            f"{environment_name}-lb-controller-policy",
            description=f"Policy for AWS Load Balancer Controller in {environment_name}",
            policy=lb_controller_policy_json
        )
        
        # Attach policy to role
        lb_controller_policy_attachment = aws.iam.RolePolicyAttachment(
            f"{environment_name}-lb-controller-policy-attachment",
            role=lb_controller_role.name,
            policy_arn=lb_controller_policy.arn
        )
        
        # Install AWS Load Balancer Controller using Helm with a unique service account name
        lb_controller_chart = k8s.helm.v3.Release(
            "aws-load-balancer-controller",
            chart="aws-load-balancer-controller",
            version="1.4.6",
            repository_opts=k8s.helm.v3.RepositoryOptsArgs(
                repo="https://aws.github.io/eks-charts"
            ),
            namespace="kube-system",
            values={
                "clusterName": cluster_name,
                "region": region,
                "vpcId": vpc_id,
                "serviceAccount": {
                    "create": True,
                    "name": lb_controller_sa_name,
                    "annotations": {
                        "eks.amazonaws.com/role-arn": lb_controller_role.arn
                    }
                }
            },
            opts=pulumi.ResourceOptions(
                provider=k8s_provider
            )
        )
        
        addon_outputs["lb_controller_role_arn"] = lb_controller_role.arn
        addon_outputs["aws_lb_controller_installed"] = True

# Deploy External DNS if enabled
if external_dns_enabled and route53_zone_id:
    # Skip External DNS installation if we're using a dummy cluster name in destroy mode
    if cluster_name == "cluster-dummy-destroy" and is_destroy_mode:
        pulumi.log.warn("⚠️ Skipping External DNS installation in destroy mode with dummy cluster name")
        addon_outputs["external_dns_installed"] = False
        addon_outputs["external_dns_skipped_in_destroy_mode"] = True
    else:
        # Generate unique service account name to avoid conflicts
        external_dns_sa_name = f"external-dns-{environment_name}"
        
        # Create IAM role for External DNS
        external_dns_role = aws.iam.Role(
            f"{environment_name}-external-dns-role",
            assume_role_policy=pulumi.Output.all(oidc_url, oidc_arn).apply(
                lambda args: json.dumps({
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {
                                "Federated": args[1]
                            },
                            "Action": "sts:AssumeRoleWithWebIdentity",
                            "Condition": {
                                "StringEquals": {
                                    f"{args[0].replace('https://', '')}:sub": f"system:serviceaccount:kube-system:{external_dns_sa_name}"
                                }
                            }
                        }
                    ]
                })
            )
        )
    
    if not cluster_name == "cluster-dummy-destroy" or not is_destroy_mode:
        # Only run this block if we're not in destroy mode with a dummy cluster name
        # Create policy for External DNS using a properly formatted hardcoded policy string
        route53_arn = f"arn:aws:route53:::hostedzone/{route53_zone_id}"
        external_dns_policy_json = f"""{{
  "Version": "2012-10-17",
  "Statement": [
    {{
      "Effect": "Allow",
      "Action": [
        "route53:ChangeResourceRecordSets"
      ],
      "Resource": [
        "{route53_arn}"
      ]
    }},
    {{
      "Effect": "Allow",
      "Action": [
        "route53:ListHostedZones",
        "route53:ListResourceRecordSets"
      ],
      "Resource": [
        "*"
      ]
    }}
  ]
}}"""
        
        # Create the policy with the JSON string
        external_dns_policy = aws.iam.Policy(
            f"{environment_name}-external-dns-policy",
            description=f"Policy for External DNS in {environment_name}",
            policy=external_dns_policy_json
        )
        
        # Attach policy to role
        external_dns_policy_attachment = aws.iam.RolePolicyAttachment(
            f"{environment_name}-external-dns-policy-attachment",
            role=external_dns_role.name,
            policy_arn=external_dns_policy.arn
        )
        
        # Install External DNS using Helm with the latest version and a unique service account name
        external_dns_chart = k8s.helm.v3.Release(
            "external-dns",
            chart="external-dns",
            version="8.8.0",  # Current Bitnami chart version
            repository_opts=k8s.helm.v3.RepositoryOptsArgs(
                repo="https://charts.bitnami.com/bitnami"
            ),
            namespace="kube-system",
            values={
                "provider": "aws",
                "aws": {
                    "region": region,
                    "zoneType": "public",
                    # Use IAM role authentication via service account
                    "roleArn": external_dns_role.arn
                },
                "serviceAccount": {
                    "create": True,
                    "name": external_dns_sa_name,
                    # Important: add annotation for IAM role
                    "annotations": {
                        "eks.amazonaws.com/role-arn": external_dns_role.arn
                    }
                },
                "txtOwnerId": route53_zone_id,
                "domainFilters": [
                    pulumi.Output.all(route53_zone_id).apply(
                        lambda args: aws.route53.get_zone(zone_id=args[0]).name
                    )
                ],
                # Additional parameters for compatibility with new version
                "rbac": {
                    "create": True,
                    "pspEnabled": False
                },
                "podSecurityContext": {
                    "fsGroup": 65534,  # For running in non-privileged mode
                    "runAsUser": 65534
                }
            },
            opts=pulumi.ResourceOptions(
                provider=k8s_provider
            )
        )
        
        addon_outputs["external_dns_role_arn"] = external_dns_role.arn
        addon_outputs["external_dns_installed"] = True

# Deploy Secrets Manager CSI Driver if enabled
if secrets_manager_enabled:
    # Skip Secrets Manager CSI Driver installation if we're using a dummy cluster name in destroy mode
    if cluster_name == "cluster-dummy-destroy" and is_destroy_mode:
        pulumi.log.warn("⚠️ Skipping Secrets Manager CSI Driver installation in destroy mode with dummy cluster name")
        addon_outputs["secrets_manager_installed"] = False
        addon_outputs["secrets_manager_skipped_in_destroy_mode"] = True
    else:
        # Generate unique service account names to avoid conflicts
        secrets_manager_sa_name = f"csi-secrets-store-provider-aws-{environment_name}"
        csi_driver_sa_name = f"secrets-store-csi-driver-{environment_name}"
        
        # Create IAM role for Secrets Manager CSI Driver
        secrets_manager_role = aws.iam.Role(
            f"{environment_name}-secrets-manager-role",
            assume_role_policy=pulumi.Output.all(oidc_url, oidc_arn).apply(
                lambda args: json.dumps({
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {
                                "Federated": args[1]
                            },
                            "Action": "sts:AssumeRoleWithWebIdentity",
                            "Condition": {
                                "StringEquals": {
                                    f"{args[0].replace('https://', '')}:sub": f"system:serviceaccount:kube-system:{secrets_manager_sa_name}"
                                }
                            }
                        }
                    ]
                })
            )
        )
    
    if not cluster_name == "cluster-dummy-destroy" or not is_destroy_mode:
        # Only run this block if we're not in destroy mode with a dummy cluster name
        # Create policy for Secrets Manager CSI Driver using a clean hardcoded policy string
        # This approach avoids any potential JSON formatting issues
        secrets_manager_policy_json = """{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue",
        "secretsmanager:DescribeSecret"
      ],
      "Resource": [
        "arn:aws:secretsmanager:*:*:secret:*"
      ]
    }
  ]
}"""
        
        # Create the IAM policy with the JSON string
        secrets_manager_policy = aws.iam.Policy(
            f"{environment_name}-secrets-manager-policy",
            description=f"Policy for Secrets Manager CSI Driver in {environment_name}",
            policy=secrets_manager_policy_json
        )
        
        # Attach policy to role
        secrets_manager_policy_attachment = aws.iam.RolePolicyAttachment(
            f"{environment_name}-secrets-manager-policy-attachment",
            role=secrets_manager_role.name,
            policy_arn=secrets_manager_policy.arn
        )
        
        # Install Secrets Store CSI Driver using Helm with a unique service account name
        secrets_store_chart = k8s.helm.v3.Release(
            "secrets-store-csi-driver",
            chart="secrets-store-csi-driver",
            version="1.2.4",
            repository_opts=k8s.helm.v3.RepositoryOptsArgs(
                repo="https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts"
            ),
            namespace="kube-system",
            values={
                "syncSecret": {
                    "enabled": True
                },
                "enableSecretRotation": True,
                "serviceAccount": {
                    "create": True,
                    "name": csi_driver_sa_name
                }
            },
            opts=pulumi.ResourceOptions(
                provider=k8s_provider
            )
        )
        
        # Install AWS Secrets Manager Provider using Helm with a unique service account name
        secrets_manager_provider_chart = k8s.helm.v3.Release(
            "secrets-store-csi-driver-provider-aws",
            chart="secrets-store-csi-driver-provider-aws",
            version="0.2.0",
            repository_opts=k8s.helm.v3.RepositoryOptsArgs(
                repo="https://aws.github.io/secrets-store-csi-driver-provider-aws"
            ),
            namespace="kube-system",
            values={
                "serviceAccount": {
                    "create": True,
                    "name": secrets_manager_sa_name,
                    "annotations": {
                        "eks.amazonaws.com/role-arn": secrets_manager_role.arn
                    }
                }
            },
            opts=pulumi.ResourceOptions(
                provider=k8s_provider,
                depends_on=[secrets_store_chart]
            )
        )
        
        addon_outputs["secrets_manager_role_arn"] = secrets_manager_role.arn
        addon_outputs["secrets_manager_installed"] = True

# Create GitHub Container Registry secret if auth value is provided
if ghcr_auth_value:
    # Create secret for GitHub Container Registry
    ghcr_secret = k8s.core.v1.Secret(
        "ghcr-secret",
        metadata=k8s.meta.v1.ObjectMetaArgs(
            name=ghcr_secret_name,
            namespace=ghcr_namespace
        ),
        type="kubernetes.io/dockerconfigjson",
        data={
            ".dockerconfigjson": pulumi.Output.all(ghcr_auth_value).apply(
                lambda args: base64.b64encode(
                    json.dumps({
                        "auths": {
                            "ghcr.io": {
                                "auth": args[0]
                            }
                        }
                    }).encode("utf-8")
                ).decode("utf-8")
            )
        },
        opts=pulumi.ResourceOptions(provider=k8s_provider)
    )
    
    addon_outputs["ghcr_secret_name"] = ghcr_secret.metadata["name"]
    addon_outputs["ghcr_secret_namespace"] = ghcr_namespace

# Deploy Strimzi (Kafka) if enabled and ArgoCD is not enabled
if strimzi_enabled and not (argocd_enabled and argocd_apps_enabled):
    # Install Strimzi directly using Pulumi resources
    strimzi_resources = setup_strimzi(
        k8s_provider=k8s_provider,
        environment_name=environment_name,
        namespace="kafka",
        kafka_version=kafka_version,
        kafka_replicas=1 if environment_name == "development" else 3,
        zookeeper_replicas=1 if environment_name == "development" else 3,
        kafka_storage_size="10Gi",
        zookeeper_storage_size="10Gi",
        replication_factor=kafka_replication_factor,
        min_insync_replicas=kafka_min_insync_replicas
        # Note: certificate_arn will be read from the addons config inside the function
    )
    
    addon_outputs["strimzi_installed"] = True
    addon_outputs["kafka_installed"] = True
    addon_outputs["kafka_bootstrap_brokers"] = f"{kafka_subdomain}.{environment_name}.{domain}:9092"

# Deploy Airflow if enabled and ArgoCD is not enabled
if airflow_enabled and not (argocd_enabled and argocd_apps_enabled):
    # Install Airflow directly using Pulumi resources
    airflow_resources = setup_airflow(
        k8s_provider=k8s_provider,
        environment_name=environment_name,
        namespace="airflow",
        airflow_version=airflow_version
        # Note: certificate_arn will be read from the addons config inside the function
    )
    
    addon_outputs["airflow_installed"] = True
    addon_outputs["airflow_url"] = f"https://{airflow_subdomain}.{environment_name}.{domain}"

# Deploy Keycloak if enabled and ArgoCD is not enabled
if keycloak_enabled and not (argocd_enabled and argocd_apps_enabled):
    # Install Keycloak directly using Pulumi resources
    keycloak_resources = setup_keycloak(
        k8s_provider=k8s_provider,
        environment_name=environment_name,
        namespace="keycloak",
        keycloak_version=keycloak_version,
        admin_password=argocd_admin_password  # Reuse ArgoCD password for simplicity
        # Note: certificate_arn will be read from the addons config inside the function
    )
    
    addon_outputs["keycloak_installed"] = True
    addon_outputs["keycloak_url"] = keycloak_url

# Deploy Superset if enabled and ArgoCD is not enabled
if superset_enabled and not (argocd_enabled and argocd_apps_enabled):
    # Install Superset directly using Pulumi resources
    superset_resources = setup_superset(
        k8s_provider=k8s_provider,
        environment_name=environment_name,
        namespace="superset",
        superset_version=superset_version,
        admin_password=argocd_admin_password  # Reuse ArgoCD password for simplicity
        # Note: certificate_arn will be read from the addons config inside the function
    )
    
    addon_outputs["superset_installed"] = True
    addon_outputs["superset_url"] = f"https://{superset_subdomain}.{environment_name}.{domain}"

# ArgoCD is deprecated and removed
addon_outputs["argocd_installed"] = False
addon_outputs["argocd_message"] = "ArgoCD has been deprecated and is no longer supported in this stack."

# Setup Helm repos and update dependencies if needed
if any([strimzi_enabled, airflow_enabled, keycloak_enabled, superset_enabled]):
    # Define Helm repositories
    helm_repos = {
        "bitnami": "https://charts.bitnami.com/bitnami",
        "apache-airflow": "https://airflow.apache.org",
        "strimzi": "https://strimzi.io/charts/",
        "apache-superset": "https://apache.github.io/superset"
    }
    
    # Add Helm repositories
    add_helm_repos(helm_repos)
    
    # Define chart paths relative to repo root
    chart_paths = [
        "../../helm-charts/airflow",
        "../../helm-charts/keycloak",
        "../../helm-charts/superset"
    ]
    
    # Update chart dependencies
    update_helm_dependencies(chart_paths)

# Export outputs
for key, value in addon_outputs.items():
    pulumi.export(key, value)
