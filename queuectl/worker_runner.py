# queuectl/worker_runner.py
import argparse
import os
import sys
import time
import signal
from queuectl.worker import Worker
from queuectl.storage import JobStorage
from queuectl.config import Config

def signal_handler(signum, frame):
    print("Received shutdown signal. Exiting...")
    sys.exit(0)

def main():
    parser = argparse.ArgumentParser(description='QueueCTL Worker')
    parser.add_argument('--worker-id', type=int, required=True, help='Worker ID')
    parser.add_argument('--db', type=str, help='Path to database file')
    args = parser.parse_args()

    # Convert relative path to absolute
    if not os.path.isabs(args.db):
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        args.db = os.path.join(base_dir, args.db)
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Set up logging
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, f'worker_{args.worker_id}.log')
    
    with open(log_file, 'a') as log:
        sys.stdout = log
        sys.stderr = log
        
        print(f"=== Starting Worker {args.worker_id} ===")
        print(f"Database: {args.db}")
        
        try:
            storage = JobStorage(args.db)
            config = Config()
            stop_event = type('Event', (), {'is_set': lambda: False})  # Dummy event
            
            worker = Worker(args.worker_id, storage, config, stop_event)
            worker.run()
            
        except Exception as e:
            print(f"Fatal error in worker {args.worker_id}: {e}")
            raise

if __name__ == '__main__':
    main()