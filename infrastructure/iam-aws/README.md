# IAM AWS Configuration for GitHub Actions

## Important CodeCommit Limitation

**Important Note**: AWS requires that the first CodeCommit repository in an account must be created manually through the AWS console. This is a limitation imposed by AWS and cannot be overcome with IAM permissions or by scripts.

Before deploying the VCS stack:
1. Log into the AWS Console
2. Navigate to the CodeCommit service
3. Create your first repository manually
4. After this, Pulumi can create additional repositories programmatically

## GitHub Actions Role Permission Update

To fix the permission issues encountered during VCS stack deployment, follow these steps:

1. Run the provided script to update the GitHub Actions role with necessary permissions:

```bash
cd infrastructure/iam-aws
python update_github_actions_role.py --role-name github-actions-pulumi-role
```

2. This script will:
   - Create a new IAM policy with the required permissions
   - Attach it to the GitHub Actions role
   - Ensure all necessary permissions for IAM and CodeCommit operations are granted

3. After running the script, and creating your first CodeCommit repository manually, you should be able to deploy the VCS stack successfully.

## Understanding the Error

The errors encountered were due to:

1. `MalformedPolicyDocument`: The IAM policy had syntax issues, which have been fixed by using a wildcard resource (`*`) instead of a specific ARN pattern.

2. `AccessDenied: User is not authorized to perform: iam:CreateGroup`: The GitHub Actions role didn't have permissions to create IAM groups.

3. `AccessDenied: User is not authorized to perform: codecommit:CreateRepository`: The GitHub Actions role didn't have permissions to create CodeCommit repositories.

4. `OperationNotAllowedException: CreateRepository request is not allowed because there is no existing repository in this AWS account`: This is an AWS limitation - the first repository must be created manually through the console.

## Modified Files

The following files have been modified to fix these issues:

1. `/infrastructure/vcs-aws/__main__.py` - Updated the resource pattern in the CodeCommit policy to use a wildcard (`*`) instead of a specific ARN pattern that was causing syntax errors.

2. Created new files:
   - `/infrastructure/iam-aws/github_actions_policy.json` - Defines the required permissions
   - `/infrastructure/iam-aws/update_github_actions_role.py` - Script to update the role permissions
   - `/docs/github-actions-permissions-guide.md` - Documentation on required permissions

## For Future Reference

If you encounter similar permission errors in the future:

1. Check the exact error message to identify which permissions are missing
2. Update the GitHub Actions role with the necessary permissions
3. Ensure any IAM policies have correct syntax
4. Refer to the `/docs/github-actions-permissions-guide.md` for guidance