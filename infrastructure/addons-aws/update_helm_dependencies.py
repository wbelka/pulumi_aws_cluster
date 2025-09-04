"""
Update Helm chart dependencies

This module handles the update of Helm dependencies for our charts.
"""

import os
import subprocess
import pulumi
from pulumi import Input, Output

def update_helm_dependencies(chart_paths, helm_path="helm"):
    """
    Update Helm chart dependencies for the specified charts
    
    Args:
        chart_paths: List of paths to Helm charts
        helm_path: Path to the Helm binary
        
    Returns:
        None
    """
    for chart_path in chart_paths:
        try:
            # Build dependency command
            cmd = [helm_path, "dependency", "update", chart_path]
            
            # Run command
            subprocess.run(cmd, check=True)
            pulumi.log.info(f"Successfully updated dependencies for chart: {chart_path}")
        except subprocess.CalledProcessError as e:
            pulumi.log.error(f"Failed to update dependencies for chart {chart_path}: {e}")
            raise

def add_helm_repos(repos, helm_path="helm"):
    """
    Add Helm repositories
    
    Args:
        repos: Dictionary of repo_name: repo_url
        helm_path: Path to the Helm binary
        
    Returns:
        None
    """
    for repo_name, repo_url in repos.items():
        try:
            # Add repo command
            cmd = [helm_path, "repo", "add", repo_name, repo_url]
            
            # Run command
            subprocess.run(cmd, check=True)
            pulumi.log.info(f"Successfully added Helm repository: {repo_name} ({repo_url})")
        except subprocess.CalledProcessError as e:
            pulumi.log.error(f"Failed to add Helm repository {repo_name}: {e}")
            # Do not raise, as the repository may already exist
