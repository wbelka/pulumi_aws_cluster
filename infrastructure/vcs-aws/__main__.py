"""
VCS AWS Stack Placeholder

This stack previously managed AWS CodeCommit repositories,
but has been deprecated as CodeCommit is no longer used.
This is now a placeholder stack for backwards compatibility.
"""

import pulumi
from pulumi import Config

# Load configuration
config = Config()
environment_name = config.require("environment_name")
target_cloud = config.require("target_cloud")

# Export empty outputs for backward compatibility
pulumi.export("vcs_stack_message", "VCS Stack is deprecated. No resources were created.")
