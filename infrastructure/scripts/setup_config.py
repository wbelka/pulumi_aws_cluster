#!/usr/bin/env python3
"""
Script to configure a Pulumi stack from a unified configuration file.

This script extracts parameters from a unified configuration file and 
configures individual Pulumi stacks according to their type and target cloud.
"""

import argparse
import yaml
import subprocess
import os
import json
from pathlib import Path

def setup_stack_config(env_name, cloud, stack_type, read_only=False):
    """
    Configures the stack configuration based on a unified configuration file
    
    Args:
        env_name: Environment name (development, production)
        cloud: Target cloud (aws, azure, gcp)
        stack_type: Stack type (network, iam, compute, addons)
        read_only: If True, only reads the configuration without setting Pulumi parameters
    """
    # Path to the unified configuration file - search either in the project root or in the config directory
    base_path = Path(__file__).resolve().parent.parent.parent.parent
    config_path = base_path / f"config/{env_name}.yaml"
    
    if not config_path.exists():
        config_path = base_path / "pulumi/infrastructure/config" / f"{env_name}.yaml"
    
    if not config_path.exists():
        raise FileNotFoundError(f"Could not find configuration file for environment {env_name}. "
                               f"Searched at path {config_path}")
    
    print(f"Using configuration from file: {config_path}")
    
    # Load configuration
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    # Check that the configuration contains the required sections
    if 'environment_name' not in config:
        raise ValueError(f"Configuration file is missing the mandatory 'environment_name' field")
    
    if 'target_cloud' not in config:
        raise ValueError(f"Configuration file is missing the mandatory 'target_cloud' field")
    
    # If the specified cloud does not match the target in the config, issue a warning
    if cloud != config['target_cloud']:
        print(f"WARNING: Requested cloud '{cloud}' differs from the target '{config['target_cloud']}' in the configuration")
    
    # In read-only mode, do not set any Pulumi parameters
    if read_only:
        # Print the company name for GitHub Actions if it is specified
        if "company_name" in config:
            company_name = config["company_name"]
            print(f"Found company_name: {company_name}")
            
            # For the new GitHub Actions syntax
            if "GITHUB_OUTPUT" in os.environ:
                with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                    f.write(f"company_name={company_name}\n")
        else:
            print("WARNING: company_name not found in configuration file")
        
        return
    
    # Basic settings for all stacks
    setup_general_config(config.get("general", {}))
    
    # Settings for the cloud provider
    if cloud == "aws":
        aws_region = config.get("general", {}).get("default_region")
        if aws_region:
            set_pulumi_config("aws:region", aws_region)
    
    # Settings for a specific layer
    if stack_type == "base":
        # Read-only configuration without setting specific parameters
        pass
    elif stack_type == "network":
        setup_layer_config(config.get("networking", {}))
        if cloud in config.get("cloud_specific", {}):
            setup_layer_config(config["cloud_specific"][cloud].get("networking", {}))
    elif stack_type == "iam":
        setup_layer_config(config.get("iam", {}))
        if cloud in config.get("cloud_specific", {}):
            setup_layer_config(config["cloud_specific"][cloud].get("iam", {}))
    elif stack_type == "compute":
        setup_layer_config(config.get("compute", {}))
        if cloud in config.get("cloud_specific", {}):
            setup_layer_config(config["cloud_specific"][cloud].get("compute", {}))
    elif stack_type == "addons":
        setup_layer_config(config.get("addons", {}))
        if cloud in config.get("cloud_specific", {}):
            setup_layer_config(config["cloud_specific"][cloud].get("addons", {}))
    
    # Always set cloud_specific.aws.account_id for all stacks if available
    if cloud == "aws" and "cloud_specific" in config and "aws" in config["cloud_specific"]:
        if "account_id" in config["cloud_specific"]["aws"]:
            account_id = config["cloud_specific"]["aws"]["account_id"]
            # Use path style for nested keys (--path flag)
            set_pulumi_config("cloud_specific.aws.account_id", account_id, use_path=True)
            # Also set it as a direct key for simpler access
            set_pulumi_config("aws_account_id", account_id)
    
    # Set general metadata
    set_pulumi_config("environment_name", config["environment_name"])
    set_pulumi_config("target_cloud", config["target_cloud"])
    
    # Set the company name if it is specified
    if "company_name" in config:
        set_pulumi_config("company_name", config["company_name"])
        
        # Add the company name to the GitHub environment for access in the workflow
        print(f"::set-output name=company_name::{config['company_name']}")
        
        # For the new GitHub Actions syntax
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write(f"company_name={config['company_name']}\n")

def setup_general_config(config):
    """Sets general configuration parameters"""
    for key, value in config.items():
        if isinstance(value, dict):
            for sub_key, sub_value in value.items():
                full_key = f"{key}:{sub_key}"
                set_pulumi_config(full_key, sub_value)
        else:
            set_pulumi_config(key, value)

def setup_layer_config(config):
    """Sets configuration parameters for a specific layer"""
    for key, value in config.items():
        set_pulumi_config(key, value)

def set_pulumi_config(key, value, use_path=False):
    """Sets a single Pulumi configuration parameter
    
    Args:
        key: Configuration key
        value: Value
        use_path: If True, uses the --path flag for nested keys
    """
    if isinstance(value, dict):
        # For dictionaries, always use --path and convert to JSON
        subprocess.run(["pulumi", "config", "set", "--path", key, json.dumps(value)], check=True)
    elif isinstance(value, list):
        # For lists, convert to JSON
        subprocess.run(["pulumi", "config", "set", key, json.dumps(value)], check=True)
    elif isinstance(value, bool):
        # For boolean values, use the string "true" or "false"
        if use_path:
            subprocess.run(["pulumi", "config", "set", "--path", key, str(value).lower()], check=True)
        else:
            subprocess.run(["pulumi", "config", "set", key, str(value).lower()], check=True)
    else:
        # For all other types, convert to a string
        if use_path:
            subprocess.run(["pulumi", "config", "set", "--path", key, str(value)], check=True)
        else:
            subprocess.run(["pulumi", "config", "set", key, str(value)], check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Setup Pulumi stack configuration")
    parser.add_argument("--env", required=True, help="Environment name (development, production)")
    parser.add_argument("--cloud", required=True, help="Target cloud (aws, azure, gcp)")
    parser.add_argument("--stack-type", required=True, 
                      help="Stack type (network, iam, compute, addons, base)")
    parser.add_argument("--read-only", action="store_true", help="Read configuration without setting Pulumi config")
    
    args = parser.parse_args()
    
    # For the "base" type, use read-only mode
    read_only = args.read_only or args.stack_type == "base"
    setup_stack_config(args.env, args.cloud, args.stack_type, read_only=read_only)
