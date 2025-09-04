#!/usr/bin/env python3
"""
Script to extract Pulumi stack outputs and save them to a JSON file.

This script executes the `pulumi stack output --json` command and saves
the results to the specified file, which can be used by other stacks.
"""

import argparse
import json
import subprocess
import os
from pathlib import Path

def extract_stack_outputs(output_file):
    """
    Extracts stack outputs and saves them to a JSON file
    
    Args:
        output_file: Path to the file for saving the results
    """
    # Create the directory for output_file if it doesn't exist
    os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
    
    # Get stack outputs in JSON format
    try:
        result = subprocess.run(
            ["pulumi", "stack", "output", "--json"], 
            capture_output=True, 
            text=True, 
            check=True
        )
        
        outputs = json.loads(result.stdout)
        
        # Save the results to a file
        with open(output_file, 'w') as f:
            json.dump(outputs, f, indent=2)
        
        print(f"Stack outputs saved to {output_file}")
        print(f"Extracted {len(outputs)} output values")
        return outputs
    except subprocess.CalledProcessError as e:
        print(f"Error executing 'pulumi stack output': {e}")
        print(f"STDOUT: {e.stdout}")
        print(f"STDERR: {e.stderr}")
        raise
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON output: {e}")
        print(f"Output was: {result.stdout}")
        raise

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract Pulumi stack outputs")
    parser.add_argument("--output-file", required=True, 
                      help="Path to save stack outputs as JSON")
    
    args = parser.parse_args()
    extract_stack_outputs(args.output_file)
