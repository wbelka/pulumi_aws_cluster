"""
IAM AWS Stack for Pulumi Multi-Stack Architecture

This stack manages AWS IAM resources:
- IAM roles for EKS clusters
- IAM roles for node groups
- IAM roles for S3 access
- KMS keys for encryption
- Policy attachments
- GitHub Actions permissions for infrastructure deployment
"""

import pulumi
import pulumi_aws as aws
import json
from pulumi import Config

# Load configuration
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Get inputs from network stack
inputs_config = Config("inputs")
s3_buckets = config.get("s3_buckets")
if s3_buckets:
    s3_buckets = s3_buckets.split(",")
else:
    s3_buckets = []

# Specific IAM configuration
admin_group_name = config.get("admin_group_name") or f"infra-admins-{environment_name}"
eks_admin_role_name = config.get("eks_admin_role_name") or f"MyEksAdminRole-{environment_name}"
node_group_role_name = config.get("node_group_role_name") or f"MyNodeGroupRole-{environment_name}"

# Note: EKS users configuration is now handled in addons-aws stack

# AWS-specific configuration
aws_config = Config("aws")
account_id = config.get_int("account_id")

# Check that account_id is actually set
if not account_id:
    # Get the current account via the AWS API
    current = aws.get_caller_identity()
    account_id = current.account_id
    
# Create the correct ARN for the root user in the account
root_arn = f"arn:aws:iam::{account_id}:root"

# Create KMS key for EKS encryption
kms_key = aws.kms.Key(
    f"{environment_name}-eks-kms-key",
    description=f"KMS key for EKS cluster {environment_name}",
    enable_key_rotation=True,
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "Enable IAM User Permissions",
                "Effect": "Allow",
                "Principal": {
                    "AWS": root_arn
                },
                "Action": "kms:*",
                "Resource": "*"
            },
            {
                "Sid": "Allow EKS service to use the key",
                "Effect": "Allow",
                "Principal": {
                    "Service": "eks.amazonaws.com"
                },
                "Action": [
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ReEncrypt*",
                    "kms:GenerateDataKey*",
                    "kms:DescribeKey"
                ],
                "Resource": "*"
            },
            {
                "Sid": "Allow attachment of persistent resources",
                "Effect": "Allow",
                "Principal": {
                    "AWS": root_arn
                },
                "Action": [
                    "kms:CreateGrant",
                    "kms:ListGrants",
                    "kms:RevokeGrant"
                ],
                "Resource": "*",
                "Condition": {
                    "Bool": {
                        "kms:GrantIsForAWSResource": "true"
                    }
                }
            }
        ]
    }),
    # Tags are enabled, as the required policy was configured manually
    tags={
        "Name": f"{environment_name}-eks-kms-key",
        f"kubernetes.io/cluster/{environment_name}": "owned",
        "Environment": environment_name
    }
)

# Create alias for the KMS key
kms_alias = aws.kms.Alias(
    f"{environment_name}-eks-kms-alias",
    name=f"alias/{environment_name}-eks-key",
    target_key_id=kms_key.id
)

# Create IAM role for EKS cluster
eks_role = aws.iam.Role(
    f"{environment_name}-eks-role",
    # Use only allowed characters in the name
    name=eks_admin_role_name.replace('${environment_name}', environment_name),
    assume_role_policy=aws.iam.get_policy_document(
        statements=[{
            "actions": ["sts:AssumeRole"],
            "principals": [{
                "type": "Service", 
                "identifiers": ["eks.amazonaws.com"]
            }]
        }]
    ).json,
    tags={
        "Name": eks_admin_role_name.replace('${environment_name}', environment_name),
        "Environment": environment_name
    }
)

# Create IAM role for Node Group
node_role = aws.iam.Role(
    f"{environment_name}-node-group-role",
    # Use only allowed characters in the name
    name=node_group_role_name.replace('${environment_name}', environment_name),
    assume_role_policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "Service": "ec2.amazonaws.com"
                },
                "Action": "sts:AssumeRole"
            }
        ]
    }),
    tags={
        "Name": node_group_role_name.replace('${environment_name}', environment_name),
        "Environment": environment_name
    }
)

# Create IAM role for S3 access
s3_role = aws.iam.Role(
    f"{environment_name}-s3-role",
    # Use a generated name, as there is no variable for this role in the config
    name=f"{environment_name}-s3-access-role",
    assume_role_policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "Service": "ec2.amazonaws.com"
                },
                "Action": "sts:AssumeRole"
            }
        ]
    }),
    tags={
        "Name": f"{environment_name}-s3-access-role",
        "Environment": environment_name
    }
)

# Create policy for S3 access
s3_policy = aws.iam.Policy(
    f"{environment_name}-s3-policy",
    description=f"Policy for S3 access in {environment_name} environment",
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "s3:GetObject",
                    "s3:PutObject",
                    "s3:ListBucket",
                    "s3:DeleteObject"
                ],
                # Provide access to any S3 if there are no explicitly specified buckets
                "Resource": [f"arn:aws:s3:::{bucket}" for bucket in s3_buckets] + 
                           [f"arn:aws:s3:::{bucket}/*" for bucket in s3_buckets] if s3_buckets else ["arn:aws:s3:::*", "arn:aws:s3:::*/*"]
            }
        ]
    })
)

# Create policy for additional node permissions
node_additional_policy = aws.iam.Policy(
    f"{environment_name}-node-additional-policy",
    description=f"Additional permissions for EKS nodes in {environment_name} environment",
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "eks:DescribeCluster",
                    "eks:ListClusters",
                    "eks:DescribeNodegroup",
                    "eks:ListNodegroups",
                    "eks:ListUpdates",
                    "eks:AccessKubernetesApi"
                ],
                "Resource": "*"
            },
            {
                "Effect": "Allow",
                "Action": [
                    "ec2:CreateTags",
                    "ec2:AttachVolume",
                    "ec2:DetachVolume"
                ],
                "Resource": "*"
            }
        ]
    })
)

# Create policy for KMS access
kms_policy = aws.iam.Policy(
    f"{environment_name}-kms-policy",
    description=f"KMS access policy for {environment_name} environment",
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "kms:Encrypt",
                    "kms:Decrypt",
                    "kms:ListGrants",
                    "kms:DescribeKey"
                ],
                "Resource": "*"
            }
        ]
    })
)

# Create policy for MSK access if needed
cluster_name = config.get("cluster_name") or environment_name
msk_policy = aws.iam.Policy(
    f"{environment_name}-msk-policy",
    description=f"MSK access policy for {environment_name} environment",
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "kafka-cluster:Connect",
                    "kafka-cluster:DescribeCluster",
                    "kafka-cluster:DescribeClusterDynamicConfiguration",
                    "kafka-cluster:DescribeClusterV2"
                ],
                "Resource": [
                    f"arn:aws:kafka:*:*:cluster/{cluster_name}-msk/*"
                ]
            },
            {
                "Effect": "Allow",
                "Action": [
                    "kafka-cluster:CreateTopic",
                    "kafka-cluster:DeleteTopic",
                    "kafka-cluster:DescribeTopic",
                    "kafka-cluster:AlterTopic",
                    "kafka-cluster:WriteData",
                    "kafka-cluster:ReadData"
                ],
                "Resource": [
                    f"arn:aws:kafka:*:*:topic/{cluster_name}-msk/*"
                ]
            },
            {
                "Effect": "Allow",
                "Action": [
                    "kafka-cluster:CreateGroup",
                    "kafka-cluster:DeleteGroup",
                    "kafka-cluster:DescribeGroup",
                    "kafka-cluster:AlterGroup"
                ],
                "Resource": [
                    f"arn:aws:kafka:*:*:group/{cluster_name}-msk/*"
                ]
            },
            {
                "Effect": "Allow",
                "Action": [
                    "kafka:GetBootstrapBrokers",
                    "kafka:DescribeCluster",
                    "kafka:DescribeClusterV2",
                    "kafka:ListClusters"
                ],
                "Resource": "*"
            }
        ]
    })
)

# Attach policies to roles
# Attach MSK policy to node role
msk_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-msk-policy-attachment",
    role=node_role.name,
    policy_arn=msk_policy.arn
)

# Attach KMS policy to node role
kms_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-kms-policy-attachment",
    role=node_role.name,
    policy_arn=kms_policy.arn
)

# Attach S3 policy to node role
s3_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-s3-policy-attachment",
    role=node_role.name,
    policy_arn=s3_policy.arn
)

# Attach additional node policy
node_additional_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-node-additional-policy-attachment",
    role=node_role.name,
    policy_arn=node_additional_policy.arn
)

# Attach AWS managed policies to roles
managed_policy_arns = {
    "worker": "arn:aws:iam::aws:policy/AmazonEKSWorkerNodePolicy",
    "cni": "arn:aws:iam::aws:policy/AmazonEKS_CNI_Policy",
    "ecr": "arn:aws:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly",
    "cloudwatch": "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy",
    "ebs": "arn:aws:iam::aws:policy/service-role/AmazonEBSCSIDriverPolicy",
    "ssm": "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# Attach managed policies to node role
node_policy_attachments = {}
for key, policy_arn in managed_policy_arns.items():
    node_policy_attachments[key] = aws.iam.RolePolicyAttachment(
        f"{environment_name}-node-{key}-policy-attachment",
        role=node_role.name,
        policy_arn=policy_arn
    )

# Attach cluster policy to EKS role
eks_cluster_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-eks-cluster-policy",
    role=eks_role.name,
    policy_arn="arn:aws:iam::aws:policy/AmazonEKSClusterPolicy"
)

# Attach S3 policy to S3 role
s3_role_policy_attachment = aws.iam.RolePolicyAttachment(
    f"{environment_name}-s3-only-policy-attachment",
    role=s3_role.name,
    policy_arn=s3_policy.arn
)

# Create policy for GitHub Actions to manage VCS resources
github_actions_policy = aws.iam.Policy(
    f"{environment_name}-github-actions-vcs-policy",
    description=f"Policy for GitHub Actions to manage VCS resources in {environment_name}",
    policy=json.dumps({
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Action": [
                    "iam:CreateGroup",
                    "iam:DeleteGroup",
                    "iam:GetGroup",
                    "iam:ListGroups",
                    "iam:UpdateGroup",
                    "iam:AttachGroupPolicy",
                    "iam:DetachGroupPolicy",
                    "iam:ListGroupPolicies",
                    "iam:ListAttachedGroupPolicies",
                    "iam:CreatePolicy",
                    "iam:DeletePolicy",
                    "iam:GetPolicy",
                    "iam:ListPolicies",
                    "iam:CreatePolicyVersion",
                    "iam:DeletePolicyVersion",
                    "iam:GetPolicyVersion",
                    "iam:ListPolicyVersions",
                    "iam:SetDefaultPolicyVersion",
                    "codecommit:*",
                    "organizations:DescribeOrganization",
                    "organizations:ListAccounts",
                    "organizations:ListRoots",
                    "organizations:ListOrganizationalUnitsForParent",
                    "organizations:ListAccountsForParent"
                ],
                "Resource": "*"
            }
        ]
    })
)

# Try to attach the policy to the GitHub Actions role if it exists
try:
    github_actions_role_name = "github-actions-pulumi-role"
    github_actions_role = aws.iam.get_role(name=github_actions_role_name)
    
    github_actions_policy_attachment = aws.iam.RolePolicyAttachment(
        f"{environment_name}-github-actions-vcs-policy-attachment",
        role=github_actions_role.name,
        policy_arn=github_actions_policy.arn
    )
except Exception as e:
    # Role doesn't exist yet or cannot be accessed
    pulumi.log.warn(f"Could not attach policy to GitHub Actions role: {str(e)}")
    pulumi.log.info("You'll need to manually attach the policy to your GitHub Actions role")

# Export outputs
pulumi.export("eks_role_arn", eks_role.arn)
pulumi.export("node_role_arn", node_role.arn)
pulumi.export("s3_role_arn", s3_role.arn)
pulumi.export("kms_key_arn", kms_key.arn)
pulumi.export("kms_key_id", kms_key.id)
pulumi.export("github_actions_policy_arn", github_actions_policy.arn)
