# QueueCTL Storage Locations

This document explains where QueueCTL stores all its data and files.

## Storage Location

All QueueCTL data is stored in the **current working directory** where you run the commands.

**Current location:** `C:\Users\ASUS\OneDrive\Documents\flam_prj\`

---

## Files and Directories

### 1. Job Database: `queuectl.db`

**Location:** `queuectl.db` (in current directory)

**Purpose:** SQLite database containing all job data

**Contains:**
- All job records (pending, processing, completed, failed, dead)
- Job metadata (id, command, state, attempts, timestamps, etc.)
- Job output and error messages
- Exit codes

**File Size:** Grows as you add more jobs (currently ~20KB)

**Example:**
```
C:\Users\ASUS\OneDrive\Documents\flam_prj\queuectl.db
```

**To view database:**
```bash
# Use SQLite command-line tool (if installed)
sqlite3 queuectl.db

# Or use QueueCTL commands
python -m queuectl.cli list
python -m queuectl.cli status
```

**To delete/reset:**
```bash
# Stop workers first
python -m queuectl.cli worker stop

# Delete the database file
del queuectl.db  # Windows
rm queuectl.db    # Linux/macOS
```

---

### 2. Configuration File: `queuectl_config.json`

**Location:** `queuectl_config.json` (in current directory)

**Purpose:** Stores system configuration settings

**Contains:**
- `max_retries`: Default maximum retry attempts (default: 3)
- `backoff_base`: Exponential backoff base (default: 2.0)
- `worker_count`: Default worker count (default: 1)
- `job_timeout`: Job execution timeout in seconds (default: None)

**Example content:**
```json
{
  "max_retries": 3,
  "backoff_base": 2.0,
  "worker_count": 1,
  "job_timeout": null
}
```

**Note:** This file is created automatically when you set configuration values.

**To view:**
```bash
python -m queuectl.cli config get
```

**To modify:**
```bash
python -m queuectl.cli config set max_retries 5
```

**To delete/reset:**
```bash
del queuectl_config.json  # Windows
rm queuectl_config.json   # Linux/macOS
```

---

### 3. Lock Directory: `.queuectl_locks/`

**Location:** `.queuectl_locks/` (hidden directory in current directory)

**Purpose:** File-based locks to prevent duplicate job processing

**Contains:**
- Temporary lock files for each job being processed
- Format: `<job_id>.lock`
- Each lock file contains the process ID (PID) of the worker processing the job

**Example:**
```
.queuectl_locks/
  ├── test1.lock
  ├── test2.lock
  └── ...
```

**Note:** 
- Lock files are automatically created and deleted during job processing
- If workers crash, lock files may remain (they'll be cleaned up on next run)
- This is a hidden directory (starts with `.`)

**To view (Windows PowerShell):**
```powershell
dir .queuectl_locks -Force
```

**To view (Linux/macOS):**
```bash
ls -la .queuectl_locks/
```

**To clean up manually:**
```bash
# Stop workers first
python -m queuectl.cli worker stop

# Delete lock directory
rmdir /s .queuectl_locks  # Windows
rm -rf .queuectl_locks    # Linux/macOS
```

---

## Current Storage Status

Based on your current setup:

```
C:\Users\ASUS\OneDrive\Documents\flam_prj\
├── queuectl.db              (20,480 bytes) - Contains jobs: test1, test2
├── queuectl_config.json     (if exists) - Configuration settings
└── .queuectl_locks/         (if workers are running) - Lock files
```

**Current jobs in database:**
- `test1` - pending
- `test2` - pending

---

## Why "Job already exists" Error?

The error `Error: Job 'test1' already exists` occurs because:

1. **Job IDs must be unique** - Each job must have a unique identifier
2. **Jobs persist in database** - Even after processing, jobs remain in the database
3. **Database persists across sessions** - The `queuectl.db` file keeps all job history

**Solutions:**

### Option 1: Use a different job ID
```bash
python -m queuectl.cli enqueue '{"id":"test1-new","command":"echo Hello World"}'
```

### Option 2: Delete the existing job (if needed)
You would need to manually delete from the database or reset it.

### Option 3: Check existing jobs first
```bash
python -m queuectl.cli list
```

---

## Changing Storage Location

Currently, QueueCTL stores data in the current working directory. To change this:

### Option 1: Change working directory
```bash
cd C:\path\to\desired\location
python -m queuectl.cli enqueue '{"id":"job1","command":"echo Hello"}'
```

### Option 2: Modify code (advanced)
Edit `queuectl/storage.py` and `queuectl/config.py` to use custom paths.

---

## Backup and Migration

### Backup all data:
```bash
# Copy all QueueCTL files
copy queuectl.db backup_queuectl.db
copy queuectl_config.json backup_queuectl_config.json
xcopy .queuectl_locks backup_locks /E /I
```

### Restore from backup:
```bash
copy backup_queuectl.db queuectl.db
copy backup_queuectl_config.json queuectl_config.json
```

---

## Database Inspection

### Using SQLite (if installed):

```bash
# Open database
sqlite3 queuectl.db

# View all jobs
SELECT * FROM jobs;

# View jobs by state
SELECT * FROM jobs WHERE state = 'pending';

# View specific job
SELECT * FROM jobs WHERE id = 'test1';

# Exit
.quit
```

### Using QueueCTL commands:

```bash
# List all jobs
python -m queuectl.cli list

# List by state
python -m queuectl.cli list --state pending

# View status
python -m queuectl.cli status
```

---

## Cleanup and Reset

To completely reset QueueCTL:

```bash
# 1. Stop all workers
python -m queuectl.cli worker stop

# 2. Delete database
del queuectl.db

# 3. Delete configuration (optional)
del queuectl_config.json

# 4. Delete locks (optional)
rmdir /s .queuectl_locks
```

**Warning:** This will delete all job history and configuration!

---

## File Permissions

Make sure QueueCTL has read/write permissions in the current directory:
- **Read:** To load existing jobs and configuration
- **Write:** To create/update database, config, and lock files

---

## Troubleshooting

### Database locked error
- **Cause:** Another process is using the database
- **Solution:** Stop all workers: `python -m queuectl.cli worker stop`

### Lock files not cleaning up
- **Cause:** Workers crashed or were killed
- **Solution:** Manually delete `.queuectl_locks/` directory

### Configuration not saving
- **Cause:** No write permissions
- **Solution:** Check directory permissions

### Jobs not persisting
- **Cause:** Database file not being created
- **Solution:** Check current directory and permissions

---

## Summary

| Item | Location | Purpose | Persistence |
|------|----------|---------|-------------|
| Jobs | `queuectl.db` | SQLite database | Permanent |
| Config | `queuectl_config.json` | JSON config file | Permanent |
| Locks | `.queuectl_locks/` | Lock files | Temporary |

All files are stored in the **current working directory** where you run QueueCTL commands.

