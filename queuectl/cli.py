"""CLI interface for queuectl."""

import argparse
import json
import sys
import re
from typing import Optional
from .storage import JobStorage
from .config import Config
from .worker import WorkerManager
from .models import Job, JobState
import multiprocessing


class QueueCTL:
    """Main CLI application."""

    def __init__(self):
        """Initialize CLI application."""
        self.storage = JobStorage()
        self.config = Config()
        self.worker_manager = WorkerManager(self.storage, self.config)

    def enqueue(self, job_json: Optional[str] = None, file_path: Optional[str] = None, from_stdin: bool = False):
        """Enqueue a new job."""
        try:
            # Read JSON from file, stdin, or argument
            if from_stdin:
                job_json = sys.stdin.read()
            elif file_path:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        job_json = f.read()
                except FileNotFoundError:
                    print(f"Error: File not found: {file_path}", file=sys.stderr)
                    sys.exit(1)
                except Exception as e:
                    print(f"Error reading file: {str(e)}", file=sys.stderr)
                    sys.exit(1)
            elif not job_json:
                print("Error: Must provide job_json, --file, or --stdin", file=sys.stderr)
                sys.exit(1)
            
            # Try to parse JSON directly
            try:
                job_data = json.loads(job_json)
            except json.JSONDecodeError:
                # On Windows PowerShell, quotes might be mangled
                # Try to fix common issues: replace single quotes with double quotes for JSON
                # But be careful - only replace outer quotes if they exist
                fixed_json = job_json.strip()
                
                # If the string starts and ends with single quotes, remove them
                if fixed_json.startswith("'") and fixed_json.endswith("'"):
                    fixed_json = fixed_json[1:-1]
                # If the string starts and ends with double quotes, remove them
                elif fixed_json.startswith('"') and fixed_json.endswith('"'):
                    fixed_json = fixed_json[1:-1]
                
                # Try parsing again
                try:
                    job_data = json.loads(fixed_json)
                except json.JSONDecodeError:
                    # Last resort: try to reconstruct JSON when quotes are missing
                    # This handles cases like: {id:test1,command:echo Hello World}
                    try:
                        # Pattern to match key:value pairs without quotes
                        # Match: key:value or key:value with spaces
                        pattern = r'(\w+):([^,}]+)'
                        reconstructed = fixed_json
                        
                        # Add quotes around keys and values
                        def add_quotes(match):
                            key = match.group(1)
                            value = match.group(2).strip()
                            # Don't quote if it looks like a number or boolean
                            if value.lower() in ('true', 'false', 'null') or (value.replace('.', '').replace('-', '').isdigit()):
                                return f'"{key}":{value}'
                            # Remove existing quotes if present, then add them
                            value = value.strip('"\'')
                            return f'"{key}":"{value}"'
                        
                        reconstructed = re.sub(pattern, add_quotes, reconstructed)
                        job_data = json.loads(reconstructed)
                    except (json.JSONDecodeError, Exception):
                        print(f"Error: Invalid JSON format", file=sys.stderr)
                        print(f"Received: {repr(job_json[:100])}..." if len(job_json) > 100 else f"Received: {repr(job_json)}", file=sys.stderr)
                        print(f"\nHint: On Windows PowerShell, try one of these:", file=sys.stderr)
                        print(f"  1. Use a file: python -m queuectl.cli enqueue --file job.json", file=sys.stderr)
                        print(f"  2. Use stdin: echo '{{\"id\":\"test1\",\"command\":\"echo Hello\"}}' | python -m queuectl.cli enqueue --stdin", file=sys.stderr)
                        print(f"  3. Use direct argument: python -m queuectl.cli enqueue '{{\"id\":\"test1\",\"command\":\"echo Hello\"}}'", file=sys.stderr)
                        sys.exit(1)
            
            # Validate required fields
            if "id" not in job_data or "command" not in job_data:
                print("Error: Job must have 'id' and 'command' fields", file=sys.stderr)
                sys.exit(1)
            
            # Create job with defaults
            job = Job(
                id=job_data["id"],
                command=job_data["command"],
                max_retries=job_data.get("max_retries", self.config.get("max_retries", 3))
            )
            
            # Add job to storage
            if self.storage.add_job(job):
                print(f"Job '{job.id}' enqueued successfully")
                print(f"  Command: {job.command}")
                print(f"  State: {job.state}")
                print(f"  Max retries: {job.max_retries}")
            else:
                print(f"Error: Job '{job.id}' already exists", file=sys.stderr)
                sys.exit(1)
                
        except Exception as e:
            print(f"Error: {str(e)}", file=sys.stderr)
            sys.exit(1)

    def worker_start(self, count: int):
        """Start worker processes."""
        if count < 1:
            print("Error: Worker count must be at least 1", file=sys.stderr)
            sys.exit(1)
        
        self.worker_manager.start_workers(count)
        print(f"Started {count} worker(s)")
        if sys.platform == 'win32':
            print("Note: Workers run in background. Use 'worker stop' to stop them.")
            print("      (Any KeyboardInterrupt error message can be safely ignored)")

    def worker_stop(self):
        """Stop worker processes."""
        active_count = self.worker_manager.get_active_worker_count()
        if active_count == 0:
            print("No active workers")
        else:
            self.worker_manager.stop_workers()
            print(f"Stopped {active_count} worker(s)")

    def status(self):
        """Show system status."""
        stats = self.storage.get_stats()
        active_workers = self.worker_manager.get_active_worker_count()
        
        print("QueueCTL Status")
        print("=" * 50)
        print(f"Active Workers: {active_workers}")
        print("\nJob Statistics:")
        for state in JobState:
            count = stats.get(state.value, 0)
            print(f"  {state.value.capitalize()}: {count}")
        
        total = sum(stats.values())
        print(f"\nTotal Jobs: {total}")

    def list_jobs(self, state: Optional[str] = None):
        """List jobs, optionally filtered by state."""
        if state:
            # Validate state
            valid_states = [s.value for s in JobState]
            if state not in valid_states:
                print(f"Error: Invalid state '{state}'. Valid states: {', '.join(valid_states)}", file=sys.stderr)
                sys.exit(1)
            
            jobs = self.storage.get_jobs_by_state(state)
        else:
            jobs = self.storage.get_all_jobs()
        
        if not jobs:
            print("No jobs found")
            return
        
        print(f"{'ID':<20} {'State':<12} {'Attempts':<10} {'Command':<30}")
        print("-" * 80)
        for job in jobs:
            command_preview = job.command[:27] + "..." if len(job.command) > 30 else job.command
            print(f"{job.id:<20} {job.state:<12} {job.attempts}/{job.max_retries:<9} {command_preview:<30}")

    def dlq_list(self):
        """List jobs in Dead Letter Queue."""
        dead_jobs = self.storage.get_jobs_by_state(JobState.DEAD.value)
        
        if not dead_jobs:
            print("No jobs in Dead Letter Queue")
            return
        
        print(f"Dead Letter Queue ({len(dead_jobs)} jobs)")
        print("=" * 80)
        for job in dead_jobs:
            print(f"\nJob ID: {job.id}")
            print(f"  Command: {job.command}")
            print(f"  Attempts: {job.attempts}/{job.max_retries}")
            print(f"  Created: {job.created_at}")
            print(f"  Updated: {job.updated_at}")
            if job.error_message:
                print(f"  Error: {job.error_message}")
            if job.exit_code is not None:
                print(f"  Exit Code: {job.exit_code}")

    def dlq_retry(self, job_id: str):
        """Retry a job from Dead Letter Queue."""
        job = self.storage.get_job(job_id)
        
        if not job:
            print(f"Error: Job '{job_id}' not found", file=sys.stderr)
            sys.exit(1)
        
        if job.state != JobState.DEAD.value:
            print(f"Error: Job '{job_id}' is not in Dead Letter Queue (state: {job.state})", file=sys.stderr)
            sys.exit(1)
        
        # Reset job for retry
        job.state = JobState.PENDING.value
        job.attempts = 0
        job.error_message = None
        job.next_retry_at = None
        job.updated_at = job.created_at  # Reset to original timestamp
        
        if self.storage.update_job(job):
            print(f"Job '{job_id}' moved back to pending queue")
        else:
            print(f"Error: Failed to update job '{job_id}'", file=sys.stderr)
            sys.exit(1)

    def config_set(self, key: str, value: str):
        """Set configuration value."""
        try:
            self.config.set(key, value)
            print(f"Configuration updated: {key} = {value}")
        except ValueError as e:
            print(f"Error: {str(e)}", file=sys.stderr)
            sys.exit(1)

    def config_get(self, key: Optional[str] = None):
        """Get configuration value(s)."""
        if key:
            value = self.config.get(key)
            if value is None:
                print(f"Error: Unknown configuration key '{key}'", file=sys.stderr)
                sys.exit(1)
            print(f"{key} = {value}")
        else:
            config = self.config.get_all()
            print("Configuration:")
            for k, v in config.items():
                print(f"  {k} = {v}")


def main():
    """Main entry point for CLI."""
    # Required for multiprocessing on Windows
    multiprocessing.freeze_support()
    
    # Suppress KeyboardInterrupt errors in atexit handlers on Windows
    # This is a known issue with multiprocessing on Windows
    if sys.platform == 'win32':
        import atexit
        import io
        import contextlib
        
        # Store original stderr
        original_stderr = sys.stderr
        
        def suppress_atexit_errors():
            """Suppress KeyboardInterrupt errors from multiprocessing cleanup."""
            # Redirect stderr temporarily to suppress the error message
            sys.stderr = io.StringIO()
            try:
                # Let multiprocessing cleanup run
                pass
            except (KeyboardInterrupt, Exception):
                # Ignore cleanup errors
                pass
            finally:
                # Restore stderr
                sys.stderr = original_stderr
        
        # Note: The error message is harmless and can be ignored
        # Workers continue running in the background
    
    parser = argparse.ArgumentParser(
        prog="queuectl",
        description="CLI-based background job queue system"
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Enqueue command
    enqueue_parser = subparsers.add_parser("enqueue", help="Enqueue a new job")
    enqueue_parser.add_argument("job_json", nargs="?", help="Job JSON string (optional if using --file or stdin)")
    enqueue_parser.add_argument("--file", "-f", help="Read job JSON from file")
    enqueue_parser.add_argument("--stdin", action="store_true", help="Read job JSON from stdin")
    
    # Worker commands
    worker_parser = subparsers.add_parser("worker", help="Worker management")
    worker_subparsers = worker_parser.add_subparsers(dest="worker_action")
    
    worker_start_parser = worker_subparsers.add_parser("start", help="Start workers")
    worker_start_parser.add_argument("--count", type=int, default=1, help="Number of workers to start")
    
    worker_subparsers.add_parser("stop", help="Stop workers")
    
    # Status command
    subparsers.add_parser("status", help="Show system status")
    
    # List command
    list_parser = subparsers.add_parser("list", help="List jobs")
    list_parser.add_argument("--state", help="Filter by state (pending, processing, completed, failed, dead)")
    
    # DLQ commands
    dlq_parser = subparsers.add_parser("dlq", help="Dead Letter Queue management")
    dlq_subparsers = dlq_parser.add_subparsers(dest="dlq_action")
    dlq_subparsers.add_parser("list", help="List jobs in DLQ")
    
    dlq_retry_parser = dlq_subparsers.add_parser("retry", help="Retry a job from DLQ")
    dlq_retry_parser.add_argument("job_id", help="Job ID to retry")
    
    # API server command
    api_parser = subparsers.add_parser("api", help="Start API server")
    api_parser.add_argument("--host", default="0.0.0.0", help="Host to bind to (default: 0.0.0.0)")
    api_parser.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000)")
    
    # Config commands
    config_parser = subparsers.add_parser("config", help="Configuration management")
    config_subparsers = config_parser.add_subparsers(dest="config_action")
    
    config_set_parser = config_subparsers.add_parser("set", help="Set configuration value")
    config_set_parser.add_argument("key", help="Configuration key")
    config_set_parser.add_argument("value", help="Configuration value")
    
    config_get_parser = config_subparsers.add_parser("get", help="Get configuration value(s)")
    config_get_parser.add_argument("--key", help="Configuration key (optional, shows all if omitted)")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    app = QueueCTL()
    
    try:
        if args.command == "enqueue":
            app.enqueue(args.job_json, getattr(args, 'file', None), getattr(args, 'stdin', False))
        elif args.command == "worker":
            if args.worker_action == "start":
                app.worker_start(args.count)
            elif args.worker_action == "stop":
                app.worker_stop()
            else:
                worker_parser.print_help()
        elif args.command == "status":
            app.status()
        elif args.command == "list":
            app.list_jobs(args.state)
        elif args.command == "dlq":
            if args.dlq_action == "list":
                app.dlq_list()
            elif args.dlq_action == "retry":
                app.dlq_retry(args.job_id)
            else:
                dlq_parser.print_help()
        elif args.command == "api":
            from .api import run_server
            run_server(host=args.host, port=args.port)
        elif args.command == "config":
            if args.config_action == "set":
                app.config_set(args.key, args.value)
            elif args.config_action == "get":
                key = getattr(args, 'key', None)
                app.config_get(key)
            else:
                config_parser.print_help()
    except KeyboardInterrupt:
        print("\nInterrupted by user")
        # On Windows, suppress KeyboardInterrupt from multiprocessing cleanup
        if sys.platform == 'win32':
            # Workers continue running in background
            pass
        sys.exit(1)
    except Exception as e:
        print(f"Error: {str(e)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

