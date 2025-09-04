# GitHub Actions Role Permissions Guide

This document outlines the required permissions needed for the GitHub Actions role that is used to deploy Pulumi stacks.

## Overview

The GitHub Actions role (`github-actions-pulumi-role`) requires specific permissions to manage various AWS resources. This includes VPC, EC2, IAM, EKS, CodeCommit and other resources needed for the infrastructure.

## Important CodeCommit Limitation

**Important Note**: AWS requires that the first CodeCommit repository in an account must be created manually through the AWS console. This is an AWS limitation that cannot be overcome with IAM permissions.

Before deploying the VCS stack, you must:
1. Log into the AWS Console
2. Navigate to the CodeCommit service
3. Create your first repository manually
4. After this, Pulumi can create additional repositories programmatically

## Required Permissions

While AWS managed policies like `AmazonEC2FullAccess` and `AmazonVPCFullAccess` can be used, certain stacks (especially the VCS stack) require specific permissions that might not be included in those managed policies.

### Minimum VCS Stack Permissions

For the VCS stack to deploy successfully, the role needs these permissions:

```json
{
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
        "iam:CreatePolicy",
        "iam:DeletePolicy",
        "iam:GetPolicy",
        "iam:ListPolicies",
        "iam:CreatePolicyVersion",
        "iam:DeletePolicyVersion",
        "iam:GetPolicyVersion",
        "iam:ListPolicyVersions",
        "iam:SetDefaultPolicyVersion",
        "codecommit:CreateRepository",
        "codecommit:DeleteRepository",
        "codecommit:GetRepository",
        "codecommit:ListRepositories",
        "codecommit:UpdateRepository",
        "codecommit:TagResource",
        "codecommit:UntagResource"
      ],
      "Resource": "*"
    }
  ]
}
```

## Updating Role Permissions

We've provided a script to update the GitHub Actions role with the necessary permissions. Run it with:

```bash
cd infrastructure/iam-aws
python update_github_actions_role.py --role-name github-actions-pulumi-role
```

## Troubleshooting Permissions Issues

If you encounter permission errors during stack deployment:

1. Identify the missing permissions from the error message
2. Add them to the GitHub Actions role using:
   ```bash
   aws iam attach-role-policy --role-name github-actions-pulumi-role --policy-arn <POLICY_ARN>
   ```
   or create a custom policy with the missing permissions.

3. For IAM policy syntax errors, check:
   - Missing or extra quotes/brackets
   - Invalid characters in resource names
   - Incorrectly formatted ARNs

## Best Practices

1. **Least Privilege**: Only grant the permissions necessary for the deployment
2. **Regular Audits**: Periodically review and update role permissions
3. **Condition Keys**: Use condition keys to restrict actions to specific resources
4. **Temporary Credentials**: Use short-lived session tokens for GitHub Actions

Remember that the GitHub Actions role should have the minimum permissions needed to deploy the infrastructure, but no more than that.