#!/usr/bin/env python3
"""
Script to load outputs from a previous stack and set them as configuration parameters.

This script loads the outputs previously saved by the extract_outputs.py script,
and sets them as configuration parameters with the "inputs:" prefix.
"""

import argparse
import json
import subprocess
import os

def load_stack_outputs(inputs_file):
    """
    Loads outputs from a previous stack and sets them as configuration parameters
    
    Args:
        inputs_file: Path to the file with the outputs of the previous stack
    """
    # Check if the file exists
    if not os.path.exists(inputs_file):
        raise FileNotFoundError(f"File {inputs_file} does not exist")
    
    # Load outputs
    with open(inputs_file, 'r') as f:
        outputs = json.load(f)
    
    if not outputs:
        print(f"Warning: File {inputs_file} exists, but is empty or does not contain valid JSON")
        return
    
    # Set each parameter in the stack configuration
    for key, value in outputs.items():
        set_pulumi_config(f"inputs:{key}", value)
    
    print(f"Loaded {len(outputs)} output values from previous stack: {', '.join(outputs.keys())}")

def set_pulumi_config(key, value):
    """Sets a single Pulumi configuration parameter"""
    if isinstance(value, dict):
        # For dictionaries, use --path and convert to JSON
        subprocess.run(["pulumi", "config", "set", "--path", key, json.dumps(value)], check=True)
    elif isinstance(value, list):
        # For lists, convert to JSON
        subprocess.run(["pulumi", "config", "set", key, json.dumps(value)], check=True)
    elif isinstance(value, bool):
        # For boolean values, use the string "true" or "false"
        subprocess.run(["pulumi", "config", "set", key, str(value).lower()], check=True)
    else:
        # For all other types, convert to a string
        subprocess.run(["pulumi", "config", "set", key, str(value)], check=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load outputs from previous stack")
    parser.add_argument("--inputs-file", required=True, 
                      help="Path to JSON file with previous stack outputs")
    
    args = parser.parse_args()
    load_stack_outputs(args.inputs_file)
