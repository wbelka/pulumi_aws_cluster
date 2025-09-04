#!/usr/bin/env python3
"""
Script to update the GitHub Actions IAM role with the necessary permissions
to deploy the VCS stack.

This script:
1. Attaches the required IAM and CodeCommit permissions to the existing GitHub Actions role
2. Can be executed manually or as part of the GitHub Actions workflow

Prerequisites:
- AWS CLI installed and configured with admin permissions
- GitHub Actions role already created in AWS

Usage:
python update_github_actions_role.py --role-name github-actions-pulumi-role
"""

import argparse
import json
import subprocess
import sys

def execute_command(command):
    """Execute a shell command and return the output."""
    print(f"Executing: {' '.join(command)}")
    try:
        result = subprocess.run(command, check=True, capture_output=True, text=True)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error executing command: {e}")
        print(f"Command output: {e.stdout}")
        print(f"Command error: {e.stderr}")
        sys.exit(1)

def create_policy(policy_name, policy_document_path):
    """Create an IAM policy with the given name and document."""
    # Check if policy already exists
    try:
        list_policies_cmd = [
            "aws", "iam", "list-policies", 
            "--query", f"Policies[?PolicyName=='{policy_name}'].Arn", 
            "--output", "text"
        ]
        policy_arn = execute_command(list_policies_cmd)
        
        if policy_arn:
            print(f"Policy {policy_name} already exists with ARN: {policy_arn}")
            return policy_arn
    except Exception as e:
        print(f"Error checking if policy exists: {e}")
    
    # Create the policy
    try:
        create_policy_cmd = [
            "aws", "iam", "create-policy",
            "--policy-name", policy_name,
            "--policy-document", f"file://{policy_document_path}",
            "--query", "Policy.Arn",
            "--output", "text"
        ]
        policy_arn = execute_command(create_policy_cmd)
        print(f"Created policy {policy_name} with ARN: {policy_arn}")
        return policy_arn
    except Exception as e:
        print(f"Error creating policy: {e}")
        sys.exit(1)

def attach_policy_to_role(policy_arn, role_name):
    """Attach the given policy to the specified role."""
    try:
        # Check if policy is already attached
        list_attached_policies_cmd = [
            "aws", "iam", "list-attached-role-policies",
            "--role-name", role_name,
            "--query", f"AttachedPolicies[?PolicyArn=='{policy_arn}'].PolicyArn",
            "--output", "text"
        ]
        attached_policy = execute_command(list_attached_policies_cmd)
        
        if attached_policy:
            print(f"Policy {policy_arn} is already attached to role {role_name}")
            return
        
        # Attach policy to role
        attach_policy_cmd = [
            "aws", "iam", "attach-role-policy",
            "--role-name", role_name,
            "--policy-arn", policy_arn
        ]
        execute_command(attach_policy_cmd)
        print(f"Successfully attached policy {policy_arn} to role {role_name}")
    except Exception as e:
        print(f"Error attaching policy to role: {e}")
        sys.exit(1)

def main():
    """Main function to update the GitHub Actions role."""
    parser = argparse.ArgumentParser(description="Update GitHub Actions IAM role permissions")
    parser.add_argument("--role-name", required=True, help="Name of the GitHub Actions IAM role")
    parser.add_argument("--policy-path", default="github_actions_policy.json", 
                         help="Path to the policy document")
    
    args = parser.parse_args()
    role_name = args.role_name
    policy_path = args.policy_path
    
    # Create the policy
    policy_name = f"{role_name}-vcs-permissions"
    policy_arn = create_policy(policy_name, policy_path)
    
    # Attach the policy to the role
    attach_policy_to_role(policy_arn, role_name)
    
    print(f"Successfully updated the {role_name} with required permissions for VCS stack")

if __name__ == "__main__":
    main()