import subprocess
import time
import sys
import os
from pathlib import Path

def run_command(command, timeout=10, background=False):
    print(f"\n> {command}")
    try:
        if background:
            # For background processes, use Popen without waiting
            if command.startswith('python -m queuectl.cli worker start'):
                # Create a process that will be killed when the main process exits
                process = subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
                print(f"Started worker process (PID: {process.pid})")
                return True
            else:
                # For other background commands
                subprocess.Popen(
                    command,
                    shell=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                )
                return True
        else:
            # For regular commands, wait for completion
            result = subprocess.run(
                command,
                shell=True,
                check=False,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout
            )
            print(result.stdout)
            if result.stderr and result.stderr.strip():
                print(f"[stderr] {result.stderr}")
            return result.returncode == 0
            
    except subprocess.TimeoutExpired as e:
        print(f"[WARNING] Command timed out after {timeout} seconds")
        if hasattr(e, 'stdout') and e.stdout:
            print(f"[stdout] {e.stdout.decode()}")
        if hasattr(e, 'stderr') and e.stderr:
            print(f"[stderr] {e.stderr.decode()}")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False

def run_test_case(name, steps):
    print(f"\n{'='*50}")
    print(f"TEST: {name}")
    print(f"{'='*50}")
    
    for step in steps:
        if len(step) == 2:
            cmd, desc = step
            timeout = 10
            background = False
        elif len(step) == 3:
            cmd, desc, timeout = step
            background = False
        else:
            cmd, desc, timeout, background = step
            
        print(f"\nStep: {desc}")
        if not run_command(cmd, timeout, background):
            print(f"\n[FAILED] {name} - Step failed")
            return False
            
        # Small delay between steps
        time.sleep(1)
    
    print(f"\n[PASSED] {name}")
    return True

def main():
    # Stop any running workers first
    print("Stopping any running workers...")
    run_command("taskkill /f /im python.exe /fi \"WINDOWTITLE eq queuectl worker\"", timeout=5)
    run_command("python -m queuectl.cli worker stop", timeout=5)
    
    # Generate a unique test ID
    import uuid
    test_id = str(uuid.uuid4())[:8]
    
    # Define test cases
    test_cases = [
        ("Basic Job Completion", [
            (f'python -m queuectl.cli enqueue \'{{"id":"test-{test_id}","command":"echo Test Job {test_id}"}}\'',
             f"Enqueue job {test_id}"),
            (f'start "queuectl worker" /B cmd /c "python -m queuectl.cli worker start --count 1"',
             "Start worker in background",
             2,  # timeout
             True),  # background
            ('timeout /t 5 /nobreak >nul',
             f"Wait for job {test_id} to complete",
             5),
            (f'python -m queuectl.cli list --state completed | findstr "{test_id}"',
             f"Verify job {test_id} completed"),
            ('python -m queuectl.cli worker stop',
             'Stop worker')
        ])
    ]
    
    # Run test cases
    passed = 0
    failed = 0
    
    try:
        for name, steps in test_cases:
            try:
                if run_test_case(name, steps):
                    passed += 1
                else:
                    failed += 1
            except Exception as e:
                print(f"\n[ERROR] Test '{name}' failed with exception: {e}")
                failed += 1
            finally:
                # Ensure workers are stopped after each test case
                run_command("taskkill /f /im python.exe /fi \"WINDOWTITLE eq queuectl worker\"", timeout=5)
                run_command('python -m queuectl.cli worker stop', timeout=5)
    finally:
        # Clean up
        print("\nCleaning up...")
        run_command("taskkill /f /im python.exe /fi \"WINDOWTITLE eq queuectl worker\"", timeout=5)
        run_command("python -m queuectl.cli worker stop", timeout=5)
    
    # Print summary
    print("\n" + "="*50)
    print("TEST SUMMARY")
    print("="*50)
    print(f"Total tests: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print("="*50)
    
    sys.exit(1 if failed > 0 else 0)

if __name__ == "__main__":
    print("QueueCTL Test Runner")
    print("===================")
    main()