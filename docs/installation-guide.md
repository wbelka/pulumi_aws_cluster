### 3.1 Single deployment policy

Instead of adding multiple built-in AWS policies, you can create a single policy that includes all the necessary permissions. This is especially useful if you have reached the AWS limit of 10 policies per role.

To create a single policy:

1. In the AWS IAM console, go to the "Policies" section.
2. Click "Create policy".
3. Select the JSON tab and paste the following code:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "ec2:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "elasticloadbalancing:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "cloudwatch:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "autoscaling:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "eks:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "rds:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "route53:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": "s3:*",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "iam:AddRoleToInstanceProfile",
        "iam:AttachRolePolicy",
        "iam:CreateInstanceProfile",
        "iam:CreatePolicy",
        "iam:CreatePolicyVersion",
        "iam:CreateRole",
        "iam:DeleteInstanceProfile",
        "iam:DeletePolicy",
        "iam:DeletePolicyVersion",
        "iam:DeleteRole",
        "iam:DeleteRolePolicy",
        "iam:DetachRolePolicy",
        "iam:GetInstanceProfile",
        "iam:GetPolicy",
        "iam:GetPolicyVersion",
        "iam:GetRole",
        "iam:GetRolePolicy",
        "iam:ListAttachedRolePolicies",
        "iam:ListInstanceProfiles",
        "iam:ListInstanceProfilesForRole",
        "iam:ListPolicies",
        "iam:ListPolicyVersions",
        "iam:ListRolePolicies",
        "iam:ListRoles",
        "iam:PutRolePolicy",
        "iam:RemoveRoleFromInstanceProfile",
        "iam:TagRole",
        "iam:UntagRole",
        "iam:UpdateAssumeRolePolicy",
        "iam:UpdateRole",
        "iam:UpdateRoleDescription"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "iam:PassRole"
      ],
      "Resource": "arn:aws:iam::*:role/*",
      "Condition": {
        "StringLike": {
          "iam:PassedToService": [
            "eks.amazonaws.com",
            "ec2.amazonaws.com",
            "rds.amazonaws.com",
            "lambda.amazonaws.com",
            "elasticloadbalancing.amazonaws.com",
            "kms.amazonaws.com"
          ]
        }
      }
    },
    {
      "Effect": "Allow",
      "Action": [
        "iam:CreateServiceLinkedRole"
      ],
      "Resource": [
        "arn:aws:iam::*:role/aws-service-role/eks.amazonaws.com/*",
        "arn:aws:iam::*:role/aws-service-role/elasticloadbalancing.amazonaws.com/*",
        "arn:aws:iam::*:role/aws-service-role/autoscaling.amazonaws.com/*",
        "arn:aws:iam::*:role/aws-service-role/rds.amazonaws.com/*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "kms:CreateKey",
        "kms:DescribeKey",
        "kms:EnableKeyRotation",
        "kms:ListKeys",
        "kms:ListAliases",
        "kms:CreateAlias",
        "kms:DeleteAlias",
        "kms:UpdateAlias",
        "kms:TagResource",
        "kms:UntagResource",
        "kms:GenerateDataKey",
        "kms:Encrypt",
        "kms:Decrypt",
        "kms:ReEncrypt*",
        "kms:GenerateDataKey*",
        "kms:PutKeyPolicy",
        "kms:GetKeyPolicy",
        "kms:GetKeyRotationStatus",
        "kms:ListResourceTags",
        "kms:ScheduleKeyDeletion",
        "kms:CancelKeyDeletion",
        "kms:DisableKey",
        "kms:EnableKey",
        "kms:UpdateKeyDescription",
        "kms:ReplicateKey",
        "kms:UpdatePrimaryRegion"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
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
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:DescribeLogGroups",
        "logs:DescribeLogStreams",
        "logs:PutLogEvents",
        "logs:GetLogEvents",
        "logs:FilterLogEvents"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:GetAuthorizationToken",
        "ecr:BatchCheckLayerAvailability",
        "ecr:GetDownloadUrlForLayer",
        "ecr:GetRepositoryPolicy",
        "ecr:DescribeRepositories",
        "ecr:ListImages",
        "ecr:DescribeImages",
        "ecr:BatchGetImage",
        "ecr:InitiateLayerUpload",
        "ecr:UploadLayerPart",
        "ecr:CompleteLayerUpload",
        "ecr:PutImage"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:CreateTable",
        "dynamodb:DeleteTable",
        "dynamodb:DescribeTable",
        "dynamodb:ListTables",
        "dynamodb:UpdateTable",
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:BatchGetItem",
        "dynamodb:BatchWriteItem",
        "dynamodb:Query",
        "dynamodb:Scan"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ssm:GetParameter",
        "ssm:GetParameters",
        "ssm:GetParametersByPath",
        "ssm:PutParameter",
        "ssm:DeleteParameter",
        "ssm:DeleteParameters"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:CreateSecret",
        "secretsmanager:GetSecretValue",
        "secretsmanager:PutSecretValue",
        "secretsmanager:UpdateSecret",
        "secretsmanager:DeleteSecret",
        "secretsmanager:ListSecrets",
        "secretsmanager:DescribeSecret"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "acm:RequestCertificate",
        "acm:DeleteCertificate",
        "acm:DescribeCertificate",
        "acm:ListCertificates",
        "acm:GetCertificate"
      ],
      "Resource": "*"
    }
  ]
}
```

4. Click "Next: Tags" and add tags if required.
5. Click "Next: Review".
6. Enter a policy name, for example `PulumiDeploymentPolicy`.
7. Click "Create policy".

Then attach this policy to the GitHub Actions role, replacing the existing policies:

1. Go to the `github-actions-pulumi-role` role in the IAM console.
2. On the "Permissions" tab, detach the existing policies by clicking the "Detach" button next to each policy.
3. Click "Add permissions" and select "Attach policies".
4. Find and select the new `PulumiDeploymentPolicy` policy.
5. Click "Attach policies".

This single policy includes all the necessary permissions for deploying the infrastructure, including all the necessary permissions for working with KMS, and is configured in accordance with the principle of least privilege.

> **Note**: For production environments, it is recommended to further restrict access by specifying specific resource ARNs.
# Infrastructure installation guide with Helm and ArgoCD

## Configuration for remote deployment via GitHub Actions

To configure automatic infrastructure deployment via GitHub Actions, you need to follow these steps:

### 1. Setting the company name in the configuration

The environment configuration file (`./pulumi/infrastructure/config/{environment}.yaml`) must specify the `company_name` parameter. This parameter is used to form unique S3 bucket names for storing the Pulumi state.

```yaml
# --- Metadata ---
environment_name: "development"
target_cloud: "aws" 
company_name: "mycompany" # Company name for resource prefix
```

### 2. Creating an S3 bucket to store the Pulumi state

Create an S3 bucket in AWS with a name that matches the format:

```
{company_name}-pulumi-state-{environment}
```

For example: `mycompany-pulumi-state-development`

```bash
# Create a bucket for development
aws s3 mb s3://mycompany-pulumi-state-development --region us-east-1

# Create a bucket for production
aws s3 mb s3://mycompany-pulumi-state-production --region us-east-1

# Enable versioning (recommended for buckets with Pulumi state)
aws s3api put-bucket-versioning --bucket mycompany-pulumi-state-development --versioning-configuration Status=Enabled
aws s3api put-bucket-versioning --bucket mycompany-pulumi-state-production --versioning-configuration Status=Enabled
```

### 3. Setting up OIDC authentication between GitHub Actions and AWS

For secure interaction between GitHub Actions and AWS without using long-lived access keys, you need to configure authentication via OpenID Connect (OIDC):

#### 3.1. Creating an OIDC provider in AWS IAM

1. Log in to the AWS Management Console and go to the IAM section.
2. In the side menu, select "Identity providers".
3. Click "Add Provider".
4. Select the "OpenID Connect" type.
5. Enter the provider URL: `https://token.actions.githubusercontent.com`
6. Enter the audience: `sts.amazonaws.com`
7. Check that the certificate has been validated and click "Add provider".

#### 3.2. Creating an IAM role for GitHub Actions

1. In the IAM console, go to the "Roles" section.
2. Click "Create role".
3. Select "Web Identity".
4. In the "Identity provider" field, select the OIDC provider you created (`token.actions.githubusercontent.com`).
5. In the "Audience" field, select `sts.amazonaws.com`.
6. Click "Next: Permissions".

#### 3.3. Setting permissions for the role

The role must have sufficient permissions to work with the necessary AWS services. For our infrastructure, the following permissions are required (AWS managed policies):

- EC2: Create and manage EC2 instances (`AmazonEC2FullAccess`)
- VPC: Create and manage VPCs, subnets, and security groups (`AmazonVPCFullAccess`)
- IAM: Manage IAM roles and policies (`IAMFullAccess`)
- EKS: Create and manage EKS clusters (`AmazonEKSClusterPolicy` and `AmazonEKSServicePolicy`)
- S3: Manage S3 buckets for Pulumi state (`AmazonS3FullAccess`)
- Route53: Manage DNS records (optional) (`AmazonRoute53FullAccess`)
- RDS: Create and manage databases (optional) (`AmazonRDSFullAccess`)
- ECR: Manage container registries (if used) (`AmazonECR-FullAccess`)
- CloudWatch: For monitoring and logging (`CloudWatchFullAccess`)

For test environments, you can use the `AdministratorAccess` policy, but for production it is recommended to create a more limited policy.

1. Select the required policies.
2. Click "Next: Tags" and add tags if needed.
3. Click "Next: Review".
4. Enter a role name, for example `github-actions-pulumi-role`.
5. Click "Create role".

#### 3.4. Setting up a trust policy

After creating the role, you need to configure a more detailed trust policy to restrict access to your repository only:

1. Find the created role in the list of IAM roles and click on it.
2. Go to the "Trust relationships" tab.
3. Click "Edit trust policy".
4. Replace the existing policy with the following:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<aws-account-id>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:<repository-owner>/<repository-name>:*"
        }
      }
    }
  ]
}
```

Replace:
- `<aws-account-id>` with your AWS account ID (e.g., `123456789012`)
- `<repository-owner>/<repository-name>` with the path to your repository (e.g., `myorg/cluster-automation`)

#### 3.5. Saving secrets in GitHub

1. In your GitHub repository, go to "Settings" > "Secrets and variables" > "Actions".
2. Click "New repository secret".
3. Create the following secrets:
   - Name: `AWS_ROLE_ARN`, Value: `arn:aws:iam::<aws-account-id>:role/github-actions-pulumi-role`
   - Name: `AWS_REGION`, Value: AWS region (e.g., `us-east-1`)
   - Name: `PULUMI_CONFIG_PASSPHRASE`, Value: [your strong password for encrypting the Pulumi state]

Also add other secrets used in your workflow:
   - `GHCR_AUTH_VALUE`: for access to GitHub Container Registry (Base64-encoded string `username:token`)
   - `ARGOCD_ADMIN_PASSWORD`: ArgoCD administrator password
   - `DB_USERNAME` and `DB_PASSWORD`: administrative (root) credentials for the created databases
   - `KEYCLOAK_CLIENT_SECRET`: Keycloak client secret

#### 3.6. Requirements for the GitHub Actions workflow

For OIDC authentication to work correctly in the GitHub Actions workflow, you need to add the following permissions:

```yaml
permissions:
  id-token: write   # This is necessary for OIDC authentication with AWS
  contents: read    # For access to the repository content
```

And use the current version of the `aws-actions/configure-aws-credentials` action:

```yaml
- name: Configure AWS Credentials
  uses: aws-actions/configure-aws-credentials@v3
  with:
    role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
    aws-region: ${{ secrets.AWS_REGION }}
```

## Required tools

Before starting the installation, make sure you have the following tools configured:

1. AWS CLI
2. kubectl
3. Pulumi CLI
4. Helm
5. Git
6. Access to GitHub repository settings (for CI/CD)

## Setting up OIDC authentication between GitHub Actions and AWS

For secure interaction between GitHub Actions and AWS without using long-lived access keys, you need to configure OpenID Connect (OIDC) authentication.

### 1. Creating an OIDC provider in AWS IAM

1. Log in to the AWS Management Console and go to the IAM section.
2. In the side menu, select "Identity providers".
3. Click "Add Provider".
4. Select the "OpenID Connect" type.
5. Enter the provider URL: `https://token.actions.githubusercontent.com`
6. Enter the audience: `sts.amazonaws.com`
7. Check that the certificate has been validated and click "Add provider".

### 2. Creating an IAM role for GitHub Actions

1. In the IAM console, go to the "Roles" section.
2. Click "Create role".
3. Select "Web Identity".
4. In the "Identity provider" field, select the OIDC provider you created (`token.actions.githubusercontent.com`).
5. In the "Audience" field, select `sts.amazonaws.com`.
6. Click "Next: Permissions".

### 3. Setting permissions for the role

The role must have sufficient permissions to work with the necessary AWS services. For our infrastructure, the following permissions are required:

1. Create a new policy or select an existing one. To deploy the infrastructure, the following permissions are required (AWS managed policies):
   - EC2: Create and manage EC2 instances (`AmazonEC2FullAccess`)
   - VPC: Create and manage VPCs, subnets, and security groups (`AmazonVPCFullAccess`)
   - IAM: Manage IAM roles and policies (`IAMFullAccess`)
   - EKS: Create and manage EKS clusters (`AmazonEKSClusterPolicy` and `AmazonEKSServicePolicy`)
   - S3: Manage S3 buckets for Pulumi state (`AmazonS3FullAccess`)
   - Route53: Manage DNS records (optional) (`AmazonRoute53FullAccess`)
   - RDS: create and manage databases (optional) (`AmazonRDSFullAccess`)
   - KMS: create and manage encryption keys (`AWSKeyManagementServicePowerUser`)
   - CloudWatch: for monitoring and logging (`CloudWatchFullAccessV2`)

   To create a full role, you can use a combination of these policies or create a more limited policy that meets your specific needs. To simplify things in development environments, you can use a single `AdministratorAccess` policy.

   > **Important**: When using KMS in your infrastructure, make sure that the GitHub Actions role has all the necessary permissions to work with KMS, including `kms:TagResource`. The absence of this permission can cause errors during deployment.

For test environments, you can use the `AdministratorAccess` policy, but for production it is recommended to create a more limited policy.

2. After selecting the policy, click "Next: Tags" and add tags if needed.
3. Click "Next: Review".
4. Enter a role name, for example `github-actions-pulumi-role`.
5. Click "Create role".

### 4. Setting up a trust policy

After creating the role, you need to configure a more detailed trust policy to restrict access to your repository only:

1. Find the created role in the list of IAM roles and click on it.
2. Go to the "Trust relationships" tab.
3. Click "Edit trust policy".
4. Replace the existing policy with a more specific one:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<aws-account-id>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:<repository-owner>/<repository-name>:*"
        }
      }
    }
  ]
}
```

Replace:
- `<aws-account-id>` with your AWS account ID (e.g., `123456789012`)
- `<repository-owner>/<repository-name>` with the path to your repository (e.g., `myorg/cluster-automation`)

5. Click "Update Trust Policy".

### 5. Creating S3 buckets for the Pulumi state

To store the Pulumi state, you need to create S3 buckets for each environment:

1. Go to the AWS Management Console, S3 section.
2. Click "Create bucket".
3. Create buckets with the names `pulumi-state-development` and `pulumi-state-production` (or other names of your choice).
4. Enable versioning for these buckets (recommended for Pulumi state).
5. Make sure that the IAM role used by GitHub Actions has read and write permissions for these buckets.

### 6. Saving secrets in GitHub

1. In your GitHub repository, go to "Settings" > "Secrets and variables" > "Actions".
2. Click "New repository secret".
3. Create two secrets:
   - Name: `AWS_ROLE_ARN`, Value: `arn:aws:iam::<aws-account-id>:role/github-actions-pulumi-role`
   - Name: `AWS_REGION`, Value: AWS region (e.g., `us-east-1`)

4. It is also recommended to add a Pulumi passphrase:
   - Name: `PULUMI_CONFIG_PASSPHRASE`, Value: [your strong password]

Also add other secrets used in your workflow, for example:
- `GHCR_AUTH_VALUE`: for access to GitHub Container Registry. This secret must be in the format of a Base64-encoded string of the form `username:token`. For example, if your GitHub login is `myuser` and you are using a personal access token `ghp_1234567890abcdef`, then you need to Base64-encode the string `myuser:ghp_1234567890abcdef`. This can be done with the command: `echo -n 'myuser:ghp_1234567890abcdef' | base64`
- `ARGOCD_ADMIN_PASSWORD`: ArgoCD administrator password
- `DB_USERNAME` and `DB_PASSWORD`: administrative (root) credentials for the created RDS/Aurora databases. These credentials will be used when creating databases and for their further management.
- `KEYCLOAK_CLIENT_SECRET`: Keycloak client secret

### 7. Checking the setup

After completing the settings, you can check that everything is working by making a small change to the infrastructure code and sending it to the repository. Make sure that the GitHub Actions workflow starts and successfully authenticates to AWS.

Now your project is configured for automatic infrastructure deployment using GitHub Actions and Pulumi.

## Installation steps

### 1. Cloning the repository

```bash
git clone https://github.com/your-org/cluster-automation.git
cd cluster-automation
```

### 2. Installing Pulumi dependencies

```bash
cd pulumi/infrastructure/addons-aws
pip install -r requirements.txt
cd ../../..
```

### 3. Deploying the AWS infrastructure

First, you need to set up the basic AWS infrastructure, including the VPC, IAM roles, EKS cluster, and necessary add-ons.

```bash
# Network layer
cd pulumi/infrastructure/network-aws
pulumi stack select network-aws-development --create
pulumi up

# IAM layer
cd ../iam-aws
pulumi stack select iam-aws-development --create
pulumi up

# Compute layer (EKS cluster)
cd ../compute-aws
pulumi stack select compute-aws-development --create
pulumi up
```

### 4. Installing ArgoCD and configuring for GitOps

```bash
cd ../addons-aws
pulumi stack select addons-aws-development --create

# Update the argocd_enabled and argocd_apps_enabled configuration if they are not enabled by default
pulumi config set addons:argocd_enabled true
pulumi config set addons:argocd_apps_enabled true

# Set the GitHub Container Registry secret for access to private images
pulumi config set --secret addons:ghcr_auth_value YOUR_GITHUB_AUTH_TOKEN

# Deploying the addons-aws stack
pulumi up
```

### 5. Configuring Helm charts

Check and, if necessary, update the application configuration in the `values-development.yaml` file:

```bash
# Edit the repository URL and other settings
vi helm-charts/apps/values-development.yaml
```

You must first update:
1. Git repository URL (`repoURL`) for each application
2. Hostnames for ingress resources
3. Component parameters (Airflow, Keycloak, Kafka/Strimzi, Superset)
4. Credentials and URLs for databases, Keycloak, and other dependencies

### 6. Deploying applications via ArgoCD

After installing ArgoCD and creating Helm charts, you can start the application deployment process:

```bash
# Make the script executable
chmod +x scripts/deploy_app_charts.sh

# Run the script for the development environment
./scripts/deploy_app_charts.sh development
```

### 7. Accessing the ArgoCD UI

After installation, you can access the ArgoCD web interface:

```bash
# Get the ArgoCD URL
pulumi stack output argocd_server_url --stack addons-aws-development

# Get the initial ArgoCD admin password (or use the one set in the configuration)
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```

Open the URL in your browser and log in with your credentials:
- Login: `admin`
- Password: obtained from the secret or specified in the configuration

### 8. Checking the deployment

After ArgoCD synchronization, check that all applications are successfully deployed:

```bash
# Check ArgoCD applications
argocd app list

# Check pods in the cluster
kubectl get pods -A
```

### 9. Configuring domain names

If you are using AWS Route53 for DNS, the domains should already be configured using External DNS. Otherwise, you will need to manually configure DNS records to access the applications.

## Updating applications

To update applications:

1. Make changes to the Helm charts in the `./helm-charts/` directory
2. Commit the changes to the Git repository
3. ArgoCD will automatically detect the changes and apply them to the cluster

For manual synchronization:
```bash
argocd app sync apps
```

## Troubleshooting

### Problems with ArgoCD

If applications are not synchronizing:

```bash
# Check the application status
argocd app get apps

# Check the ArgoCD logs
kubectl logs -n argocd -l app.kubernetes.io/name=argocd-server
```

### Problems with application deployment

```bash
# Check the pods and their status
kubectl get pods -n default

# Check the logs of the problem pod
kubectl logs -n default POD_NAME
```

### Resetting the Pulumi state

If you need to reset the Pulumi state:

```bash
pulumi stack export --stack addons-aws-development > stack.json
pulumi stack import --stack addons-aws-development < stack.json
```

## Deleting the infrastructure

To delete the entire infrastructure (in reverse order):

```bash
cd pulumi/infrastructure/addons-aws
pulumi destroy

cd ../compute-aws
pulumi destroy

cd ../iam-aws
pulumi destroy

cd ../network-aws
pulumi destroy
```

**Important:** Deleting the infrastructure will destroy all deployed resources, including applications and data.
