# Guide to using GitHub Actions for infrastructure management

This guide describes how to use GitHub Actions to automatically deploy and destroy infrastructure using Pulumi. The project implements two separate workflows that allow you to sequentially manage infrastructure components, taking into account their dependencies.

## Overview

The infrastructure is divided into the following stacks (components):

1.  **Network** - basic network resources (VPC, subnets, routing, etc.)
2.  **IAM** - identity and access management (roles, policies)
3.  **VCS** - version control system and related resources
4.  **Compute** - computing resources (EC2, EKS, etc.)
5.  **Addons** - additional components and services (ArgoCD, databases, etc.)

The stacks have the following dependencies:
- **Network** - base stack, has no dependencies
- **IAM** - depends on Network
- **VCS** - depends on Network and IAM
- **Compute** - depends on Network and IAM
- **Addons** - depends on Network, IAM, Compute and VCS

## GitHub Actions Workflows

### 1. Deploy Infrastructure

This workflow is used to **create and update** infrastructure. It automatically takes into account the dependencies between the stacks and creates them in the correct order.

#### Running the workflow

1.  Go to the "Actions" section on GitHub
2.  Select the "Deploy Infrastructure" workflow
3.  Click "Run workflow"
4.  Specify the following parameters:
    -   **Environment** - target environment (development/production)
    -   **Cloud** - target cloud provider (aws)
    -   **Stack type** - type of stack to deploy:
        -   `all` - all stacks
        -   `network` - only the network stack
        -   `iam` - IAM stack (the network will also be deployed if it doesn't exist)
        -   `vcs` - VCS stack (network and iam will also be deployed if they don't exist)
        -   `compute` - compute stack (network and iam will also be deployed if they don't exist)
        -   `addons` - addons stack (all stacks it depends on will also be deployed)

#### Features

-   The workflow automatically determines dependencies and deploys them in the correct order
-   Each stack passes its output to the next stack via artifacts
-   Stacks are launched sequentially, waiting for the previous stack to complete
-   After completion, a summary is created with the deployment results of each stack

### 2. Destroy Infrastructure

This workflow is used to **delete** infrastructure. It automatically identifies dependent stacks and removes them in reverse order to avoid dependency errors.

#### Running the workflow

1.  Go to the "Actions" section on GitHub
2.  Select the "Destroy Infrastructure" workflow
3.  Click "Run workflow"
4.  Specify the following parameters:
    -   **Environment** - target environment (development/production)
    -   **Cloud** - target cloud provider (aws)
    -   **Stack type** - type of stack to delete:
        -   `all` - all stacks
        -   `network` - network stack (all dependent stacks are also deleted: iam, vcs, compute, addons)
        -   `iam` - IAM stack (all dependent stacks are also deleted: vcs, compute, addons)
        -   `vcs` - VCS stack (all dependent stacks are also deleted: addons, if they depend on VCS)
        -   `compute` - compute stack (all dependent stacks are also deleted: addons, if they depend on Compute)
        -   `addons` - only the addons stack

#### Features

-   Stacks are deleted in reverse order, starting with the topmost (dependent) stacks
-   The workflow prevents the deletion of stacks on which other existing stacks depend
-   Before deletion, `pulumi refresh` is performed to synchronize the state with the actual state in the cloud
-   For the Addons stack, ArgoCD applications are first disabled to avoid orphaned resources
-   After completion, a summary is created with the deletion results of each stack

## Use cases

### Example 1: Deploying the entire infrastructure

To create the entire infrastructure from start to finish:
1.  Run the "Deploy Infrastructure" workflow
2.  Select environment = "development", cloud = "aws", stack_type = "all"
3.  Click "Run workflow"

### Example 2: Deleting a separate component

If you want to delete only addons without affecting other components:
1.  Run the "Destroy Infrastructure" workflow
2.  Select environment = "development", cloud = "aws", stack_type = "addons"
3.  Click "Run workflow"

### Example 3: Updating only the compute stack

To update only the computing resources (assuming other dependencies have already been created):
1.  Run the "Deploy Infrastructure" workflow
2.  Select environment = "development", cloud = "aws", stack_type = "compute"
3.  Click "Run workflow"

## Troubleshooting

### Error: Cannot delete stack due to dependencies

If you get an error when trying to delete a stack due to existing dependencies, make sure you have selected the correct stack_type when running the delete workflow. For example, if you are trying to delete a network, but you still have other stacks, the "Destroy Infrastructure" workflow will automatically delete the dependent stacks first.

### Error: Permission denied

Make sure your GitHub Actions has sufficient permissions to interact with AWS. Check your AWS role settings and make sure your GitHub secrets are configured correctly.

### Error: Stack cannot be found

If you get an error that the stack was not found, you may be trying to delete a stack that has not yet been created. Check if the stack exists in the Pulumi backend.

### Error when working with KMS keys

If you encounter errors when creating KMS keys, make sure that the GitHub Actions role has all the necessary permissions, such as:

1.  `kms:CreateKey` - to create a key
2.  `kms:PutKeyPolicy` - to set the key access policy
3.  `kms:TagResource` - to tag a key
4.  `kms:CreateAlias` - to create a key alias
5.  `kms:EnableKeyRotation` - to enable key rotation

It is recommended to add the `AWSKeyManagementServicePowerUser` AWS managed policy to the GitHub Actions role, which provides all the necessary permissions to work with KMS.

Common errors when working with KMS:

1.  **Invalid ARN Exception** - make sure the ARN format in the key policy is correct
2.  **MalformedPolicyDocumentException: The new key policy will not allow you to update the key policy in the future** - the key policy must explicitly allow key policy management for the role or root account
3.  **AccessDeniedException: User is not authorized to perform: kms:TagResource** - the GitHub Actions role does not have permission to add tags to KMS keys

## Conclusion

GitHub Actions workflows for deploying and deleting infrastructure provide a convenient way to manage a multi-component infrastructure, taking into account the dependencies between stacks. They are designed with the correct order of operations in mind to minimize errors and ensure a reliable infrastructure management process.
