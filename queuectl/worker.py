"""Worker process for executing jobs."""

import subprocess
import signal
import sys
import time
import os
from datetime import datetime, timedelta
from typing import Optional
from .storage import JobStorage
from .models import Job, JobState
from .config import Config
from .lock import JobLock


class JobExecutor:
    """Executes a single job."""

    def __init__(self, storage: JobStorage, config: Config):
        """Initialize job executor."""
        self.storage = storage
        self.config = config

    def execute(self, job: Job) -> tuple[bool, Optional[str], Optional[int], Optional[str]]:
        """
        Execute a job command.
        Returns: (success, error_message, exit_code, output)
        """
        try:
            # Update job to processing state
            job.update_state(JobState.PROCESSING)
            self.storage.update_job(job)

            # Execute command
            timeout = self.config.get("job_timeout")
            
            try:
                # Print debug info
                print(f"Executing command: {job.command}")
                
                result = subprocess.run(
                    job.command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    cwd=os.getcwd()
                )
                
                output = result.stdout + result.stderr
                exit_code = result.returncode
                
                # Always print the command output for debugging
                print(f"Command output:\n{output}")
                print(f"Exit code: {exit_code}")
                
                # A command is only successful if it exits with code 0
                success = (exit_code == 0)
                error_msg = None if success else f"Command failed with exit code {exit_code}"
                
                return (success, error_msg, exit_code, output)
                
            except subprocess.TimeoutExpired:
                return (False, f"Job timed out after {timeout} seconds", None, None)
            except Exception as e:
                return (False, f"Execution error: {str(e)}", None, None)
                
        except Exception as e:
            return (False, f"Unexpected error: {str(e)}", None, None)


class Worker:
    """Worker process that processes jobs from the queue."""

    def __init__(self, worker_id: int, storage: JobStorage, config: Config, stop_event):
        """Initialize worker."""
        self.worker_id = worker_id
        self.storage = storage
        self.config = config
        self.stop_event = stop_event
        self.executor = JobExecutor(storage, config)
        self.lock = JobLock()

    def calculate_retry_delay(self, attempts: int) -> int:
        """Calculate exponential backoff delay in seconds."""
        base = self.config.get("backoff_base", 2)
        return int(base ** attempts)

    def process_job(self, job: Job) -> bool:
        """Process a single job. Returns True if job was processed."""
        job_id = job.id
        print(f"\n=== Starting job {job_id} ===")
        print(f"Current state: {job.state}, attempts: {job.attempts}/{job.max_retries}")
        
        # Try to acquire lock
        if not self.lock.acquire(job_id):
            print(f"Could not acquire lock for job {job_id}")
            return False  # Job is already being processed

        try:
            # Re-fetch job to ensure we have latest state
            job = self.storage.get_job(job_id)
            if not job:
                print(f"Job {job_id} not found in storage")
                return False

            # Update job to processing state
            job.update_state(JobState.PROCESSING)
            self.storage.update_job(job)
            
            current_attempt = job.attempts + 1
            print(f"\n=== Executing job {job_id} ===")
            print(f"Attempt {current_attempt}/{job.max_retries}")
            print(f"Command: {job.command}")
            
            # Execute job
            success, error_msg, exit_code, output = self.executor.execute(job)
            
            job.exit_code = exit_code
            job.output = output

            if success:
                # Job completed successfully
                print(f"\n=== Job {job_id} completed successfully ===\n")
                job.update_state(JobState.COMPLETED)
                self.storage.update_job(job)
                return True
            else:
                # Job failed
                job.increment_attempts()
                job.error_message = error_msg
                job.exit_code = exit_code
                
                print(f"\n=== Job {job_id} failed ===")
                print(f"Attempt {job.attempts}/{job.max_retries}")
                print(f"Error: {error_msg}")

                if job.attempts < job.max_retries:
                    # Schedule retry with exponential backoff
                    delay = self.calculate_retry_delay(job.attempts - 1)  # -1 because we already incremented
                    next_retry = datetime.utcnow() + timedelta(seconds=delay)
                    job.next_retry_at = next_retry.isoformat() + "Z"
                    job.update_state(JobState.FAILED, f"Attempt {job.attempts}/{job.max_retries} failed: {error_msg}")
                    self.storage.update_job(job)
                    print(f"Scheduled retry {job.attempts}/{job.max_retries} in {delay} seconds")
                    print(f"Next retry at: {job.next_retry_at}")
                    print("===\n")
                    return True
                else:
                    # Max retries reached, move to DLQ
                    job.update_state(JobState.DEAD, f"Max retries ({job.max_retries}) exceeded: {error_msg}")
                    self.storage.update_job(job)
                    print(f"Job {job_id} moved to DLQ after {job.attempts} attempts")
                    return True

        finally:
            # Always release lock
            self.lock.release(job_id)

    def run(self):
        """Main worker loop that runs continuously."""
        import time
        
        # Set up logging
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'logs')
        os.makedirs(log_dir, exist_ok=True)
        log_file = os.path.join(log_dir, f'worker_{self.worker_id}.log')
        
        with open(log_file, 'a') as f:
            # Redirect stdout/stderr to log file
            import sys
            sys.stdout = f
            sys.stderr = f
            
            print(f"\n=== Worker {self.worker_id} started ===")
            
            while not (self.stop_event and self.stop_event.is_set()):
                try:
                    # Try to get a pending job
                    pending_jobs = self.storage.get_pending_jobs(limit=1)
                    
                    # If no pending jobs, check for failed jobs ready for retry
                    if not pending_jobs:
                        pending_jobs = self.storage.get_failed_jobs_ready_for_retry(limit=1)

                    if pending_jobs:
                        job = pending_jobs[0]
                        print(f"\n=== Worker {self.worker_id} processing job {job.id} ===")
                        print(f"Command: {job.command}")
                        self.process_job(job)
                        print(f"=== Worker {self.worker_id} finished job {job.id} ===")
                    else:
                        # Only log waiting message occasionally to reduce log noise
                        if int(time.time()) % 60 == 0:  # Log once per minute
                            print(f"Worker {self.worker_id} waiting for jobs...")
                        
                    # Small sleep to prevent tight loop
                    time.sleep(1)
                        
                except Exception as e:
                    print(f"\nWorker {self.worker_id} error: {e}")
                    time.sleep(5)  # Prevent tight loop on errors
            
            print(f"\n=== Worker {self.worker_id} shutting down ===")


class WorkerManager:
    """Manages multiple worker processes."""

    def __init__(self, storage: JobStorage, config: Config):
        """Initialize worker manager."""
        self.storage = storage
        self.config = config
        self.workers = []
        self.stop_events = []
        self.processes = []

    def start_workers(self, count: int):
        """Start worker processes."""
        import multiprocessing
        import subprocess
        import os
        import sys
        
        # Stop existing workers first
        self.stop_workers()

        # On Windows, we need to use a different approach to start processes
        if sys.platform == 'win32':
            # Start each worker in a new process using the same Python interpreter
            for i in range(count):
                # Build the command to start a worker
                cmd = [
                    sys.executable,
                    '-m', 'queuectl.worker_runner',
                    '--worker-id', str(i + 1),
                    '--db', str(self.storage.db_path)
                ]
                
                # Start the process with appropriate flags for Windows
                creation_flags = 0
                if os.name == 'nt':
                    creation_flags = (subprocess.CREATE_NEW_PROCESS_GROUP | 
                                    subprocess.CREATE_NO_WINDOW |
                                    0x00000008)  # DETACHED_PROCESS
                
                # Start the process
                process = subprocess.Popen(
                    cmd,
                    creationflags=creation_flags,
                    cwd=os.getcwd(),
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True
                )
                
                # Store the process for later management
                self.processes.append(process)
                print(f"Started worker process {process.pid}")
        else:
            # Original Unix-based implementation
            for i in range(count):
                stop_event = multiprocessing.Event()
                worker = Worker(i + 1, self.storage, self.config, stop_event)
                
                process = multiprocessing.Process(target=worker.run, name=f"Worker-{i+1}")
                process.daemon = False
                process.start()
                
                self.workers.append(worker)
                self.stop_events.append(stop_event)
                self.processes.append(process)

    def stop_workers(self):
        """Stop all worker processes gracefully."""
        import os
        import signal
        
        # Signal all workers to stop
        for stop_event in self.stop_events:
            stop_event.set()
        
        # On Windows, we need to terminate the processes differently
        if sys.platform == 'win32':
            for process in self.processes:
                try:
                    if process.poll() is None:  # Process is still running
                        process.terminate()
                except Exception as e:
                    print(f"Error stopping worker process: {e}")
        else:
            # Original Unix-based implementation
            for process in self.processes:
                if process.is_alive():
                    process.join(timeout=5)
            
            # Force terminate any remaining processes
            for process in self.processes:
                if process.is_alive():
                    process.terminate()
        
        self.workers = []
        self.stop_events = []
        self.processes = []

    def get_active_worker_count(self) -> int:
        """Get count of active worker processes."""
        return sum(1 for p in self.processes if p.is_alive())
