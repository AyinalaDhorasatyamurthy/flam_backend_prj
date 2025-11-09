import subprocess
import time
import sys
import os
from pathlib import Path

class TestRunner:
    def __init__(self):
        self.script_dir = Path(__file__).parent
        self.root_dir = self.script_dir.parent
        self.passed = 0
        self.failed = 0
        self.start_time = None

    def run_command(self, command, wait_seconds=0, ignore_errors=False, background=False, timeout=30):
        """Run a shell command and return its output.
        
        Args:
            command: Command to run
            wait_seconds: Seconds to wait after command completes
            ignore_errors: If True, don't fail the test on non-zero return code
            background: If True, run command in background and return the process
            timeout: Maximum time to wait for command to complete (seconds)
        """
        try:
            # Special handling for worker start commands
            if 'worker start' in command:
                # Use start /B to run in background without a new window
                command = f'start "queuectl worker" /B cmd /c "{command}"'
            
            if background:
                # For background commands, we don't wait for completion
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    cwd=str(self.root_dir),
                    text=True,
                    encoding='utf-8',
                    errors='replace'
                )
                # Small delay to let the process start
                time.sleep(1)
                return True
            else:
                # For foreground commands, wait for completion
                result = subprocess.run(
                    command,
                    shell=True,
                    check=False,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    cwd=str(self.root_dir),
                    timeout=timeout
                )
                
                # Print command output
                if result.stdout and result.stdout.strip():
                    print(result.stdout.strip())
                if result.stderr and result.stderr.strip():
                    print(f"[stderr] {result.stderr.strip()}")
                
                # Check return code
                if result.returncode != 0 and not ignore_errors:
                    print(f"[FAILED] Command failed: {command}")
                    return False
                return True
                
        except subprocess.TimeoutExpired as e:
            print(f"[WARNING] Command timed out after {timeout} seconds")
            try:
                if hasattr(e, 'stdout') and e.stdout:
                    if isinstance(e.stdout, bytes):
                        print(f"[stdout] {e.stdout.decode('utf-8', errors='replace')}")
                    else:
                        print(f"[stdout] {e.stdout}")
                if hasattr(e, 'stderr') and e.stderr:
                    if isinstance(e.stderr, bytes):
                        print(f"[stderr] {e.stderr.decode('utf-8', errors='replace')}")
                    else:
                        print(f"[stderr] {e.stderr}")
            except Exception as decode_error:
                print(f"[ERROR] Error decoding command output: {decode_error}")
            return ignore_errors
        except Exception as e:
            print(f"[ERROR] Error running command '{command}': {str(e)}")
            return ignore_errors

    def print_header(self, message):
        """Print a test section header."""
        print(f"\n{'='*50}")
        print(f"TEST: {message}")
        print(f"{'='*50}")

    def run_test(self, name, commands):
        """Run a test case with multiple commands."""
        self.print_header(f"Running Test: {name}")
        success = True
        
        try:
            for cmd_info in commands:
                if len(cmd_info) == 5:
                    cmd, wait, ignore_errors, background, timeout = cmd_info
                else:
                    # Backward compatibility
                    cmd, wait = cmd_info
                    ignore_errors = False
                    background = False
                    timeout = 30
                
                if not self.run_command(
                    cmd, 
                    wait_seconds=wait,
                    ignore_errors=ignore_errors,
                    background=background,
                    timeout=timeout
                ):
                    success = False
                    print(f"[FAILED] Command failed: {cmd}")
                    break
            
            if success:
                print(f"[PASSED] {name}")
                self.passed += 1
            else:
                print(f"[FAILED] {name}")
                self.failed += 1
                
        except KeyboardInterrupt:
            print("\nTest interrupted by user.")
            success = False
            raise
            
        finally:
            # Always try to clean up workers after each test
            self.cleanup()
            
        return success

    def cleanup(self):
        """Clean up any running workers with detailed logging and delays."""
        print("\n[INFO] ===== STARTING CLEANUP PROCESS =====")
        time.sleep(2)
        
        # Step 1: Stop workers gracefully
        print("\n[STEP 1/4] Attempting to stop workers gracefully...")
        time.sleep(2)
        self.run_command("python -m queuectl.cli worker stop", ignore_errors=True)
        print("[STATUS] Graceful stop command executed")
        time.sleep(2)
        
        # Step 2: Force kill any remaining worker processes
        print("\n[STEP 2/4] Checking for any remaining worker processes...")
        time.sleep(2)
        print("[ACTION] Looking for python.exe processes with title 'queuectl worker'")
        time.sleep(2)
        self.run_command('taskkill /f /im python.exe /fi "WINDOWTITLE eq queuectl worker"', ignore_errors=True)
        print("[STATUS] Python worker processes terminated")
        time.sleep(2)
        
        # Step 3: Check for pythonw.exe processes (for GUI workers)
        print("\n[STEP 3/4] Checking for background worker processes (pythonw.exe)...")
        time.sleep(2)
        print("[ACTION] Looking for pythonw.exe processes with title 'queuectl worker'")
        time.sleep(2)
        self.run_command('taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq queuectl worker"', ignore_errors=True)
        print("[STATUS] Background worker processes terminated")
        time.sleep(2)
        
        # Step 4: Verify cleanup
        print("\n[STEP 4/4] Verifying all workers have been stopped...")
        time.sleep(2)
        print("[STATUS] Current system status:")
        time.sleep(2)
        self.run_command("python -m queuectl.cli status", ignore_errors=True)
        
        print("\n[SUCCESS] Cleanup completed successfully!")
        print("========================================")
        time.sleep(2)
        time.sleep(2)
        self.run_command('taskkill /f /im python.exe /fi "WINDOWTITLE eq queuectl worker"', ignore_errors=True)
        
        # Step 3: Check for pythonw.exe processes (for GUI workers)
        print("[INFO] Checking for background worker processes (pythonw.exe)...")
        time.sleep(2)
        self.run_command('taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq queuectl worker"', ignore_errors=True)
        
        # Step 4: Verify cleanup
        print("[INFO] Verifying all workers have been stopped...")
        time.sleep(2)
        self.run_command("python -m queuectl.cli status", ignore_errors=True)
        
        print("[INFO] Cleanup completed successfully!")
        time.sleep(2)

    def run_all_tests(self):
        """Run all test cases."""
        self.start_time = time.time()
        
        # Register cleanup handler for Ctrl+C
        import signal
        def signal_handler(sig, frame):
            print('\nInterrupt received, cleaning up...')
            self.cleanup()
            sys.exit(0)
            
        signal.signal(signal.SIGINT, signal_handler)
        
        # Clean up any running workers before starting
        self.cleanup()
        
        # Generate a unique test run ID
        import uuid
        test_run_id = str(uuid.uuid4())[:8]  # Use first 8 chars of UUID
        
        # Define test cases with unique job IDs and better timeouts
        test_cases = [
            ("Basic Job Completion", [
                # Enqueue a test job with a simpler command
                (f'python -m queuectl.cli enqueue \'{{"id":"test-1-{test_run_id}","command":"echo Test 1 - Success"}}\'' , 
                 1, False, False, 10),
                # Start worker in background with a window title for easy cleanup
                ('start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 1"', 
                 2, False, True, 10),
                # List jobs before waiting to check initial state
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Wait longer for job to complete with increased timeout
                ('echo Waiting for job to complete...', 0, True, False, 1),
                ('timeout /t 20 /nobreak >nul', 
                 0, True, False, 20),
                # List all jobs for debugging after completion
                ('echo Job should be completed now:', 0, True, False, 1),
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Verify job completed
                (f'python -m queuectl.cli list | findstr "test-1-{test_run_id}.*completed"', 
                 1, False, False, 5),
                # Clean up
                ('python -m queuectl.cli worker stop', 
                 0, True, False, 5)
            ]),
            
            ("Failed Job Retry and DLQ", [
                # Set max retries to 2
                ('python -m queuectl.cli config set max_retries 2', 
                 1, False, False, 5),
                # Enqueue a failing job
                (f'python -m queuectl.cli enqueue \'{{"id":"test-2-fail-{test_run_id}","command":"exit 1"}}\'' , 
                 1, False, False, 10),
                # Start worker in background
                ('start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 1"', 
                 2, False, True, 10),
                # Wait longer for job to fail with retries
                ('timeout /t 30 /nobreak >nul', 
                 0, True, False, 30),
                # List all jobs for debugging
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Verify job is in dead state (after max retries)
                (f'python -m queuectl.cli list | findstr "test-2-fail-{test_run_id}.*dead"', 
                 1, False, False, 5),
                # Check DLQ (should contain the dead job)
                (f'python -m queuectl.cli dlq list | findstr "test-2-fail-{test_run_id}"', 
                 1, False, False, 5),
                # Clean up
                ('python -m queuectl.cli worker stop', 
                 0, True, False, 5)
            ]),
            
            ("Multiple Workers", [
                # Enqueue multiple jobs
                (f'python -m queuectl.cli enqueue \'{{"id":"multi-1-{test_run_id}","command":"echo Multi 1"}}\'' , 
                 1, False, False, 5),
                (f'python -m queuectl.cli enqueue \'{{"id":"multi-2-{test_run_id}","command":"echo Multi 2"}}\'' , 
                 1, False, False, 5),
                (f'python -m queuectl.cli enqueue \'{{"id":"multi-3-{test_run_id}","command":"echo Multi 3"}}\'' , 
                 1, False, False, 5),
                # Start 3 workers in background
                ('start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 3"', 
                 2, False, True, 10),
                # Wait for jobs to complete
                ('timeout /t 10 /nobreak >nul', 
                 0, True, False, 10),
                # List all jobs for debugging
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Verify jobs completed
                (f'python -m queuectl.cli list | findstr "multi-.-{test_run_id}.*completed"', 
                 1, False, False, 5),
                # Clean up
                ('python -m queuectl.cli worker stop', 
                 0, True, False, 5)
            ]),
            
            ("Invalid Command", [
                # Enqueue a job with invalid command
                (f'python -m queuectl.cli enqueue \'{{"id":"invalid-{test_run_id}","command":"fake_command_xyz"}}\'' , 
                 1, False, False, 10),
                # Start worker in background
                ('start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 1"', 
                 2, False, True, 10),
                # Wait for job to fail
                ('timeout /t 15 /nobreak >nul', 
                 0, True, False, 15),
                # List all jobs for debugging
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Verify job is in dead state (invalid commands go straight to dead)
                (f'python -m queuectl.cli list | findstr "invalid-{test_run_id}.*dead"', 
                 1, False, False, 5),
                # Clean up
                ('python -m queuectl.cli worker stop', 
                 0, True, False, 5)
            ]),
            
            ("Persistence Test", [
                # First, make absolutely sure no workers are running
                ('echo [DEBUG] Ensuring no workers are running...', 0, True, False, 1),
                ('python -m queuectl.cli worker stop', 0, True, False, 5),
                ('taskkill /f /im python.exe /fi "WINDOWTITLE eq queuectl worker"', 0, True, False, 5),
                ('taskkill /f /im pythonw.exe /fi "WINDOWTITLE eq queuectl worker"', 0, True, False, 5),
                # Clear the database to ensure a clean state
                ('python clear_database.py', 0, True, False, 5),
                # Enqueue a simple job that should stay pending
                ('echo [DEBUG] Enqueuing test job...', 0, True, False, 1),
                (f'python -m queuectl.cli enqueue \'{{"id":"persist-{test_run_id}","command":"echo Persistence Test Job"}}\'' , 
                 1, False, False, 10),
                # Immediately check job state
                ('echo [DEBUG] Checking job state immediately after enqueue:', 0, True, False, 1),
                ('python -m queuectl.cli list', 1, True, False, 5),
                # Verify job is in pending state (no workers running yet)
                (f'python -m queuectl.cli list | findstr "persist-{test_run_id}"', 
                 1, False, False, 5),
                # Start a worker to process the job
                ('echo [DEBUG] Starting worker to process job...', 0, True, False, 1),
                ('start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 1"', 
                 2, False, True, 10),
                # Wait for job to be processed
                ('echo [DEBUG] Waiting for job to complete...', 0, True, False, 1),
                ('timeout /t 10 /nobreak >nul', 0, True, False, 10),
                # Verify job completed successfully
                ('echo [DEBUG] Final job state:', 0, True, False, 1),
                ('python -m queuectl.cli list', 1, True, False, 5),
                (f'python -m queuectl.cli list | findstr "persist-{test_run_id}.*completed"', 
                 1, False, False, 5),
                (f'python -m queuectl.cli list | findstr "persist-{test_run_id}.*completed"', 
                 1, False, False, 5),
                # Clean up
                ('python -m queuectl.cli worker stop', 
                 0, True, False, 5)
            ])
        ]
        
        # Run all test cases
        for name, commands in test_cases:
            self.run_test(name, commands)
        
        # Print final status
        self.print_summary()
    
    def print_summary(self):
        """Print test summary."""
        total = self.passed + self.failed
        duration = time.time() - self.start_time if self.start_time else 0
        
        print("\n" + "="*50)
        print("TEST SUMMARY")
        print("="*50)
        print(f"Total tests: {total}")
        print(f"Passed: {self.passed}")
        print(f"Failed: {self.failed}")
        print(f"Duration: {duration:.2f} seconds")
        print("="*50)
        
        if self.failed > 0:
            print("\nSome tests failed. Please check the logs above for details.")
            sys.exit(1)
        else:
            print("\nAll tests passed successfully!")
            sys.exit(0)

if __name__ == "__main__":
    print("QueueCTL Test Runner")
    print("===================")
    
    runner = TestRunner()
    try:
        runner.run_all_tests()
    except KeyboardInterrupt:
        print("\nTest run interrupted by user.")
        runner.run_command("python -m queuectl.cli worker stop")
        sys.exit(1)
