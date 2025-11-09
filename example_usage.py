#!/usr/bin/env python3
"""
Example usage script for QueueCTL.

This script demonstrates basic usage of the QueueCTL system.
"""

import subprocess
import time
import json


def run_cmd(cmd):
    """Run a command and print output."""
    print(f"\n$ {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    print(result.stdout)
    if result.stderr:
        print(result.stderr, file=subprocess.__import__('sys').stderr)
    return result.returncode == 0


def main():
    """Run example usage."""
    print("=" * 60)
    print("QueueCTL Example Usage")
    print("=" * 60)
    
    # Clean up any existing data
    print("\n1. Cleaning up existing data...")
    run_cmd("python -m queuectl.cli worker stop")
    
    # Enqueue some jobs
    print("\n2. Enqueuing jobs...")
    
    jobs = [
        {"id": "job1", "command": "echo 'Hello from job 1'"},
        {"id": "job2", "command": "echo 'Hello from job 2'"},
        {"id": "job3", "command": "sleep 1 && echo 'Job 3 completed'"},
        {"id": "job4", "command": "echo 'Job 4 output'"},
    ]
    
    for job in jobs:
        run_cmd(f"python -m queuectl.cli enqueue '{json.dumps(job)}'")
    
    # Show status
    print("\n3. Initial status:")
    run_cmd("python -m queuectl.cli status")
    
    # List pending jobs
    print("\n4. Pending jobs:")
    run_cmd("python -m queuectl.cli list --state pending")
    
    # Start workers
    print("\n5. Starting 2 workers...")
    run_cmd("python -m queuectl.cli worker start --count 2")
    
    # Wait for jobs to process
    print("\n6. Waiting for jobs to process...")
    time.sleep(3)
    
    # Show status again
    print("\n7. Status after processing:")
    run_cmd("python -m queuectl.cli status")
    
    # List completed jobs
    print("\n8. Completed jobs:")
    run_cmd("python -m queuectl.cli list --state completed")
    
    # Show configuration
    print("\n9. Current configuration:")
    run_cmd("python -m queuectl.cli config get")
    
    # Example with failing job
    print("\n10. Testing failed job with retries...")
    failing_job = {
        "id": "failing-job",
        "command": "exit 1",  # This will fail
        "max_retries": 2
    }
    run_cmd(f"python -m queuectl.cli enqueue '{json.dumps(failing_job)}'")
    
    # Wait for retries
    print("\n11. Waiting for retries...")
    time.sleep(8)
    
    # Check DLQ
    print("\n12. Dead Letter Queue:")
    run_cmd("python -m queuectl.cli dlq list")
    
    # Stop workers
    print("\n13. Stopping workers...")
    run_cmd("python -m queuectl.cli worker stop")
    
    print("\n" + "=" * 60)
    print("Example completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()

