# run_workers.py
import os
import sys
import time
import subprocess
import signal

def start_workers(count=2):
    """Start worker processes in the background."""
    workers = []
    log_dir = os.path.join(os.path.dirname(__file__), 'queuectl', 'logs')
    os.makedirs(log_dir, exist_ok=True)
    
    for i in range(1, count + 1):
        log_file = os.path.join(log_dir, f'worker_{i}.log')
        with open(log_file, 'a') as f:
            process = subprocess.Popen(
                [sys.executable, '-m', 'queuectl.worker_runner', 
                 '--worker-id', str(i), '--db', 'queuectl/queuectl.db'],
                stdout=f,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | 
                            subprocess.CREATE_NO_WINDOW
            )
            workers.append(process)
            print(f"Started worker {i} (PID: {process.pid})")
    
    # Save PIDs to a file
    with open('worker_pids.txt', 'w') as f:
        for process in workers:
            f.write(f"{process.pid}\n")
    
    print(f"\nStarted {count} workers. Logs are in queuectl/logs/")
    print("To stop workers, run: python stop_workers.py")

def stop_workers():
    """Stop all worker processes."""
    try:
        if not os.path.exists('worker_pids.txt'):
            print("No worker processes found.")
            return
            
        with open('worker_pids.txt', 'r') as f:
            pids = [int(pid.strip()) for pid in f.readlines() if pid.strip()]
        
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
                print(f"Stopped worker with PID: {pid}")
            except (ProcessLookupError, PermissionError):
                pass
        
        os.remove('worker_pids.txt')
        print("All workers have been stopped.")
    except Exception as e:
        print(f"Error stopping workers: {e}")

if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'stop':
        stop_workers()
    else:
        count = int(sys.argv[1]) if len(sys.argv) > 1 else 2
        start_workers(count)