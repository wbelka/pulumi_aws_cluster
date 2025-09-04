# Multi-Account Deployment Guide

This guide explains how to set up and use the multi-account deployment workflow for Pulumi infrastructure.

## Overview

The multi-account deployment workflow allows you to deploy infrastructure to different AWS accounts using the same codebase. This is useful for:

- Maintaining separate development, staging, and production environments in different AWS accounts
- Isolating resources and permissions across different teams or projects
- Ensuring clean separation of costs and compliance requirements

## Prerequisites

Before using the multi-account deployment, you need to set up the following:

1. **AWS Accounts**:
   - At least one AWS account for each environment (development, staging, production)
   - IAM roles in each account that can be assumed by GitHub Actions

2. **GitHub Secrets**:
   - Account-specific role ARNs for GitHub Actions to assume
   - Account IDs for each environment
   - Any account-specific secrets (database passwords, API keys, etc.)

3. **S3 Buckets**:
   - Pulumi state buckets in each AWS account
   - Naming convention: `{company_name}-pulumi-state-{environment}-{account_id}`

## Required GitHub Secrets

Set up the following secrets in your GitHub repository:

### AWS Account Access

For each AWS account (default, testing, production):

- `AWS_DEFAULT_ACCOUNT_ID`: AWS account ID for default (development) environment
- `AWS_TESTING_ACCOUNT_ID`: AWS account ID for testing environment
- `AWS_PRODUCTION_ACCOUNT_ID`: AWS account ID for production environment
- `AWS_DEFAULT_ROLE_ARN`: IAM role ARN for GitHub Actions in default account
- `AWS_TESTING_ROLE_ARN`: IAM role ARN for GitHub Actions in testing account
- `AWS_PRODUCTION_ROLE_ARN`: IAM role ARN for GitHub Actions in production account

### Account-Specific Application Secrets

For each account, set account-specific secrets:

**Default account:**
- `DEFAULT_GHCR_AUTH_VALUE`: GitHub Container Registry auth value
- `DEFAULT_ARGOCD_ADMIN_PASSWORD`: ArgoCD admin password
- `DEFAULT_DB_USERNAME`: Database username
- `DEFAULT_DB_PASSWORD`: Database password
- `DEFAULT_KEYCLOAK_CLIENT_SECRET`: Keycloak client secret

**Testing account:**
- `TESTING_GHCR_AUTH_VALUE`
- `TESTING_ARGOCD_ADMIN_PASSWORD`
- `TESTING_DB_USERNAME`
- `TESTING_DB_PASSWORD`
- `TESTING_KEYCLOAK_CLIENT_SECRET`

**Production account:**
- `PRODUCTION_GHCR_AUTH_VALUE`
- `PRODUCTION_ARGOCD_ADMIN_PASSWORD`
- `PRODUCTION_DB_USERNAME`
- `PRODUCTION_DB_PASSWORD`
- `PRODUCTION_KEYCLOAK_CLIENT_SECRET`

### Generic Secrets (Fallbacks)

- `PULUMI_CONFIG_PASSPHRASE`: Encryption passphrase for Pulumi secrets
- `GHCR_AUTH_VALUE`: Generic GitHub Container Registry auth value
- `ARGOCD_ADMIN_PASSWORD`: Generic ArgoCD admin password
- `DB_USERNAME`: Generic database username
- `DB_PASSWORD`: Generic database password
- `KEYCLOAK_CLIENT_SECRET`: Generic Keycloak client secret

## IAM Role Setup

For each AWS account, you need to create an IAM role that GitHub Actions can assume.

1. Create a new IAM role with the following trust policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::{ACCOUNT_ID}:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:{GITHUB_OWNER}/{REPO_NAME}:*"
        }
      }
    }
  ]
}
```

2. Attach the necessary permissions policies to the role:
   - `AdministratorAccess` (for simplicity, though you may want to restrict this in production)
   - Or create custom policies for more granular control

3. Add an inline policy to allow access to the Pulumi state bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:*"],
      "Resource": [
        "arn:aws:s3:::{company_name}-pulumi-state-{environment}-{account_id}",
        "arn:aws:s3:::{company_name}-pulumi-state-{environment}-{account_id}/*"
      ]
    }
  ]
}
```

## S3 Bucket Setup

For each AWS account, create an S3 bucket to store Pulumi state:

1. Log in to the AWS account
2. Create a new S3 bucket with the name: `{company_name}-pulumi-state-{environment}-{account_id}`
3. Enable versioning on the bucket
4. Configure appropriate bucket policies and access controls

Example AWS CLI command:

```bash
aws s3api create-bucket \
  --bucket globalsim-pulumi-state-development-123456789012 \
  --region eu-north-1 \
  --create-bucket-configuration LocationConstraint=eu-north-1
  
aws s3api put-bucket-versioning \
  --bucket globalsim-pulumi-state-development-123456789012 \
  --versioning-configuration Status=Enabled
```

## Running the Workflows

### Deployment Workflow

To run the multi-account deployment workflow:

1. Go to the Actions tab in your GitHub repository
2. Select the "Multi-Account Deploy Infrastructure" workflow
3. Click "Run workflow"
4. Select the target environment (development, staging, production)
5. Select the target AWS account (default, testing, production)
6. Click "Run workflow" to start the deployment

### Destruction Workflow

To run the multi-account destruction workflow:

1. Go to the Actions tab in your GitHub repository
2. Select the "Multi-Account Destroy Infrastructure" workflow
3. Click "Run workflow"
4. Select the target environment (development, staging, production)
5. Select the target AWS account (default, testing, production)
6. Choose which stacks to destroy:
   - `all`: Destroys all stacks (addons, compute, IAM, network)
   - `addons-only`: Destroys only the addons stack
   - `compute-addons`: Destroys both compute and addons stacks
7. For production environments, you'll need to run the workflow twice:
   - First run will show what will be destroyed and exit
   - Second run with "Skip confirmation prompts" checked will perform the actual destruction
8. Click "Run workflow" to start the destruction process

**⚠️ WARNING: The destruction process is irreversible. Make sure you have selected the correct environment and account before proceeding.**

## Troubleshooting

### Common Issues

1. **IAM Role Access Issues**:
   - Make sure the GitHub OIDC provider is correctly set up in each AWS account
   - Verify the trust policy contains the correct GitHub repository path
   - Check that the role has the necessary permissions

2. **S3 Bucket Access**:
   - Verify the bucket exists in the correct AWS account
   - Ensure the IAM role has access to the bucket
   - Check for any bucket policies that might be restricting access

3. **Secret Configuration**:
   - Make sure all required secrets are set in GitHub repository settings
   - For missing account-specific secrets, the workflow will fall back to generic secrets

4. **Pulumi State Issues**:
   - If you need to reset state, you can delete the stack and create it again
   - Use `pulumi stack rm` with caution as it may orphan resources

## Best Practices

1. **Environment Isolation**:
   - Keep production resources in a separate AWS account from development
   - Use different IAM roles with appropriate permission boundaries

2. **Secret Management**:
   - Rotate secrets regularly
   - Use different secrets for different environments
   - Consider using AWS Secrets Manager or Parameter Store for sensitive values

3. **Stack Naming**:
   - Include both environment and account ID in stack names for clear identification
   - Example: `network-aws-development-123456789012`

4. **State Management**:
   - Back up Pulumi state buckets regularly
   - Enable versioning on all state buckets
   - Implement bucket lifecycle policies to manage old versions

5. **Cross-Account Resource Access**:
   - When resources in one account need to access resources in another, use cross-account IAM roles
   - Set up appropriate trust relationships between accounts