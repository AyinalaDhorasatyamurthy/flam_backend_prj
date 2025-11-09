"""File-based locking mechanism to prevent duplicate job processing."""

import os
import time
import sys
from pathlib import Path
from typing import Dict

# Platform-specific locking
if sys.platform != 'win32':
    import fcntl


class JobLock:
    """File-based lock for job processing."""

    def __init__(self, lock_dir: str = ".queuectl_locks"):
        """Initialize lock manager."""
        self.lock_dir = Path(lock_dir)
        self.lock_dir.mkdir(exist_ok=True)
        self.locks: Dict[str, object] = {}

    def _get_lock_path(self, job_id: str) -> Path:
        """Get lock file path for a job."""
        return self.lock_dir / f"{job_id}.lock"

    def acquire(self, job_id: str, timeout: float = 0.1) -> bool:
        """
        Try to acquire a lock for a job.
        Returns True if lock was acquired, False otherwise.
        """
        lock_path = self._get_lock_path(job_id)
        
        try:
            # Platform-specific locking
            if sys.platform == 'win32':
                # Windows: Use exclusive file creation (atomic operation)
                try:
                    # Try to create file exclusively (fails if exists)
                    lock_file = open(lock_path, 'x')
                    lock_file.write(str(os.getpid()))
                    lock_file.flush()
                    # Keep file open to maintain lock
                    self.locks[job_id] = lock_file
                    return True
                except (FileExistsError, IOError, OSError):
                    # File exists or lock failed
                    return False
            else:
                # Unix: Use fcntl
                try:
                    lock_file = open(lock_path, 'w')
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    lock_file.write(str(os.getpid()))
                    lock_file.flush()
                    self.locks[job_id] = lock_file
                    return True
                except (IOError, OSError):
                    try:
                        lock_file.close()
                    except:
                        pass
                    return False
            
        except (IOError, OSError):
            # Lock is held by another process
            if job_id in self.locks:
                try:
                    self.locks[job_id].close()
                except:
                    pass
                del self.locks[job_id]
            return False

    def release(self, job_id: str):
        """Release a lock for a job."""
        if job_id in self.locks:
            lock_file = self.locks[job_id]
            try:
                if sys.platform != 'win32':
                    # Unix: unlock file
                    try:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                    except:
                        pass
                lock_file.close()
            except:
                pass
            finally:
                del self.locks[job_id]
                
            # Remove lock file
            lock_path = self._get_lock_path(job_id)
            try:
                if lock_path.exists():
                    lock_path.unlink()
            except:
                pass

    def cleanup(self):
        """Clean up all locks."""
        for job_id in list(self.locks.keys()):
            self.release(job_id)

