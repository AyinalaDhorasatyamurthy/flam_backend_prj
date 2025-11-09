# QueueCTL - CLI-Based Background Job Queue System

A production-grade, CLI-based background job queue system that manages background jobs with worker processes, handles retries using exponential backoff, and maintains a Dead Letter Queue (DLQ) for permanently failed jobs.

## 📋 Table of Contents

- [Features](#features)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage](#usage)
- [Architecture](#architecture)
- [Job Lifecycle](#job-lifecycle)
- [Configuration](#configuration)
- [Testing](#testing)
- [Assumptions & Trade-offs](#assumptions--trade-offs)
- [Troubleshooting](#troubleshooting)

![alt text](workflow.png)

## ✨ Features

- ✅ **Job Management**: Enqueue, list, and manage background jobs
- ✅ **Worker Processes**: Run multiple workers in parallel
- ✅ **Automatic Retries**: Exponential backoff retry mechanism
- ✅ **Dead Letter Queue**: Handle permanently failed jobs
- ✅ **Persistent Storage**: SQLite-based storage survives restarts
- ✅ **Job Locking**: Prevents duplicate job processing
- ✅ **Graceful Shutdown**: Workers finish current jobs before exit
- ✅ **Configuration Management**: Configurable retry count and backoff
- ✅ **Cross-Platform**: Works on Windows, Linux, and macOS

## 🚀 Installation

### Prerequisites

- Python 3.8 or higher
- pip (Python package manager)

### Setup

1. **Clone or download the repository**

```bash
git clone <repository-url>
cd flam_prj
```

2. **Install the package** (optional, for development)

```bash
pip install -e .
```

Or simply use the module directly:

```bash
python -m queuectl.cli --help
```

3. **Verify installation**

```bash
python -m queuectl.cli --help
```

## 🎯 Quick Start

1. **Enqueue a job**

```bash
python -m queuectl.cli enqueue '{"id":"job1","command":"echo Hello World"}'
```

2. **Start workers**

```bash
python -m queuectl.cli worker start --count 3
```

3. **Check status**

```bash
python -m queuectl.cli status
```

4. **List jobs**

```bash
python -m queuectl.cli list
python -m queuectl.cli list --state completed
```

5. **Stop workers**

```bash
python -m queuectl.cli worker stop
```

## 💻 Usage

### Enqueue Jobs

Add a new job to the queue:

```bash
python -m queuectl.cli enqueue '{"id":"job1","command":"sleep 2"}'
```

**Job JSON Format:**
```json
{
  "id": "unique-job-id",
  "command": "echo 'Hello World'",
  "max_retries": 3
}
```

**Required fields:**
- `id`: Unique job identifier
- `command`: Shell command to execute

**Optional fields:**
- `max_retries`: Maximum retry attempts (default: 3)

**Example:**
```bash
# Simple job
python -m queuectl.cli enqueue '{"id":"test1","command":"echo test"}'

# Job with custom retries
python -m queuectl.cli enqueue '{"id":"test2","command":"sleep 5","max_retries":5}'
```

### Worker Management

**Start workers:**
```bash
# Start 1 worker (default)
python -m queuectl.cli worker start

# Start multiple workers
python -m queuectl.cli worker start --count 3
```

**Stop workers:**
```bash
python -m queuectl.cli worker stop
```

Workers will gracefully finish their current jobs before stopping.

### Status and Monitoring

**View system status:**
```bash
python -m queuectl.cli status
```

Output:
```
QueueCTL Status
==================================================
Active Workers: 3

Job Statistics:
  Pending: 5
  Processing: 2
  Completed: 10
  Failed: 1
  Dead: 0

Total Jobs: 18
```

**List jobs:**
```bash
# List all jobs
python -m queuectl.cli list

# Filter by state
python -m queuectl.cli list --state pending
python -m queuectl.cli list --state completed
python -m queuectl.cli list --state failed
python -m queuectl.cli list --state dead
```

### Dead Letter Queue (DLQ)

**List jobs in DLQ:**
```bash
python -m queuectl.cli dlq list
```

**Retry a job from DLQ:**
```bash
python -m queuectl.cli dlq retry job-id
```

This resets the job to pending state with 0 attempts, allowing it to be retried.

### Configuration

**View configuration:**
```bash
python -m queuectl.cli config get
```

**Get specific config value:**
```bash
python -m queuectl.cli config get --key max_retries
```

**Set configuration:**
```bash
# Set max retries
python -m queuectl.cli config set max_retries 5

# Set backoff base (for exponential backoff: delay = base^attempts)
python -m queuectl.cli config set backoff_base 2.5

# Set default worker count
python -m queuectl.cli config set worker_count 4

# Set job timeout (seconds, None for no timeout)
python -m queuectl.cli config set job_timeout 30
```

**Available configuration keys:**
- `max_retries`: Default maximum retry attempts (default: 3)
- `backoff_base`: Base for exponential backoff calculation (default: 2)
- `worker_count`: Default number of workers (default: 1)
- `job_timeout`: Job execution timeout in seconds (default: None, no timeout)

![alt text](<joblifecycle flow.png>)
## 🏗️ Architecture

![alt text](archflow.png)
### System Components

```
┌─────────────┐
│   CLI App   │
└──────┬──────┘
       │
       ├─── Storage (SQLite)
       ├─── Config (JSON)
       ├─── Worker Manager
       │    └─── Worker Processes (multiprocessing)
       │         └─── Job Executor
       │              └─── Job Lock (file-based)
       └─── Models (Job, JobState)
```

### Data Flow

1. **Enqueue**: Job is created and stored in SQLite database with `pending` state
2. **Worker Pickup**: Worker queries for pending jobs and acquires lock
3. **Execution**: Job command is executed via subprocess
4. **Result Handling**:
   - **Success**: Job state → `completed`
   - **Failure**: 
     - If retries available → `failed` with scheduled retry
     - If max retries exceeded → `dead` (moved to DLQ)

### Storage

- **Database**: SQLite (`queuectl.db`)
- **Configuration**: JSON file (`queuectl_config.json`)
- **Locks**: File-based locks in `.queuectl_locks/` directory

### Worker Process Model

- Uses Python's `multiprocessing` for parallel execution
- Each worker runs in a separate process
- Workers poll for jobs every 0.5 seconds
- Lock mechanism prevents duplicate processing
- Graceful shutdown: workers finish current jobs before exit

## 🔄 Job Lifecycle

```
┌─────────┐
│ pending │ ────┐
└─────────┘     │
                │ Worker picks up
                ▼
         ┌──────────────┐
         │ processing   │
         └──────────────┘
                │
                ├─── Success ────► ┌───────────┐
                │                  │ completed │
                │                  └───────────┘
                │
                └─── Failure ────► ┌─────────┐
                                   │ failed  │
                                   └─────────┘
                                          │
                                          ├─── Retries available ────► (scheduled retry)
                                          │
                                          └─── Max retries exceeded ────► ┌──────┐
                                                                           │ dead │
                                                                           └──────┘
```

**Job States:**
- `pending`: Waiting to be picked up by a worker
- `processing`: Currently being executed
- `completed`: Successfully executed
- `failed`: Failed, but retryable (will retry with exponential backoff)
- `dead`: Permanently failed (moved to DLQ after max retries)

## ⚙️ Configuration

### Retry Mechanism

Failed jobs are automatically retried with exponential backoff:

```
delay = base ^ attempts (seconds)
```

**Example with base=2:**
- Attempt 1: 2^1 = 2 seconds
- Attempt 2: 2^2 = 4 seconds
- Attempt 3: 2^3 = 8 seconds

### Job Locking

File-based locking prevents multiple workers from processing the same job:
- Uses `fcntl` on Unix/Linux/macOS
- Uses `msvcrt` on Windows
- Lock files stored in `.queuectl_locks/` directory

## 🧪 Testing

Run the test suite to validate core functionality:

```bash
python test_queuectl.py
```

**Test Coverage:**
1. ✅ Basic job completion
2. ✅ Failed job retry with backoff and DLQ
3. ✅ Multiple workers processing jobs
4. ✅ Invalid commands fail gracefully
5. ✅ Job data persists after restart

**Manual Testing Examples:**

```bash
# Test 1: Simple job
python -m queuectl.cli enqueue '{"id":"test1","command":"echo success"}'
python -m queuectl.cli worker start --count 1
sleep 2
python -m queuectl.cli list --state completed

# Test 2: Failing job
python -m queuectl.cli enqueue '{"id":"test2","command":"exit 1","max_retries":2}'
python -m queuectl.cli worker start --count 1
sleep 10  # Wait for retries
python -m queuectl.cli dlq list

# Test 3: Multiple jobs
for i in {1..5}; do
  python -m queuectl.cli enqueue "{\"id\":\"job$i\",\"command\":\"echo job$i\"}"
done
python -m queuectl.cli worker start --count 3
sleep 3
python -m queuectl.cli status
```

## 🤔 Assumptions & Trade-offs

### Assumptions

1. **Command Execution**: Jobs execute shell commands using `subprocess.run()` with shell=True
2. **Exit Codes**: Success is determined by exit code 0; any non-zero exit code is considered failure
3. **Single Machine**: Designed for single-machine deployment (not distributed)
4. **File System**: Requires file system access for locks and database

### Trade-offs

1. **SQLite vs. PostgreSQL/MySQL**: 
   - **Chosen**: SQLite for simplicity and zero-configuration
   - **Trade-off**: Not suitable for high-concurrency distributed systems

2. **File-based Locking vs. Redis/Database Locks**:
   - **Chosen**: File-based locking for simplicity
   - **Trade-off**: May have issues on network file systems

3. **Polling vs. Event-driven**:
   - **Chosen**: Polling (0.5s interval) for simplicity
   - **Trade-off**: Slight latency in job pickup (acceptable for most use cases)

4. **Multiprocessing vs. Threading**:
   - **Chosen**: Multiprocessing for true parallelism
   - **Trade-off**: Higher memory overhead, but better for CPU-bound tasks

5. **No Job Priority**:
   - **Simplification**: Jobs processed in FIFO order
   - **Future Enhancement**: Could add priority queues

6. **No Job Scheduling**:
   - **Simplification**: Jobs execute immediately when picked up
   - **Future Enhancement**: Could add `run_at` timestamp for delayed execution

## 🐛 Troubleshooting

### Workers not processing jobs

1. Check if workers are running:
```bash
python -m queuectl.cli status
```

2. Check for pending jobs:
```bash
python -m queuectl.cli list --state pending
```

3. Restart workers:
```bash
python -m queuectl.cli worker stop
python -m queuectl.cli worker start --count 1
```

### Jobs stuck in processing state

This can happen if a worker process crashes. To fix:

1. Stop all workers:
```bash
python -m queuectl.cli worker stop
```

2. Manually update stuck jobs (if needed):
```sql
sqlite3 queuectl.db "UPDATE jobs SET state='pending' WHERE state='processing';"
```

3. Restart workers:
```bash
python -m queuectl.cli worker start --count 1
```

### Lock files not cleaned up

Lock files should be cleaned up automatically. If they persist:

```bash
# Remove lock directory (when no workers are running)
rm -rf .queuectl_locks
```

### Database locked errors

If you see "database is locked" errors:

1. Ensure only one instance of workers is running
2. Check for stale processes:
```bash
# Linux/macOS
ps aux | grep queuectl

# Windows
tasklist | findstr python
```

3. Stop all workers and restart

## 🌐 API Documentation

QueueCTL provides a RESTful API for programmatic access to the job queue system.

### Starting the API Server

```bash
# Start the API server on port 8001
python -m queuectl.cli api --port 8001
```
![alt text](image.png)

### API Endpoints
![alt text](image-1.png)
![alt text](image-4.png)
![alt text](image-5.png)


### Interactive API Documentation

Once the server is running, you can access these interactive documentation pages:

1. **ReDoc Documentation** (User-friendly):
   <img width="1898" height="879" alt="image" src="https://github.com/user-attachments/assets/4627c6df-010e-4abd-9804-82802ed95928" />

   [http://localhost:8001/redoc](http://localhost:8001/redoc)
   - Clean, responsive documentation
   - Easy-to-read format
   - All endpoints with detailed descriptions

3. **Swagger UI** (Interactive):  
   [http://localhost:8001/docs](http://localhost:8001/docs)
   - Try out API endpoints directly in the browser
   - See request/response schemas
   - Test with different parameters
   
#### List All Jobs
```http
GET /jobs/
```

**Query Parameters:**
- `state`: Filter jobs by state (pending, completed, failed, dead, processing)
- `limit`: Maximum number of jobs to return (default: 100, max: 1000)

**Example:**
```bash
curl http://localhost:8001/jobs/
curl http://localhost:8001/jobs/?state=completed
```

#### Get Job by ID
```http
GET /jobs/{job_id}
```

**Example:**
```bash
curl http://localhost:8001/jobs/test-job-123
```

#### Create a New Job
```http
POST /jobs/
Content-Type: application/json

{
  "id": "job-123",
  "command": "echo Hello World",
  "max_retries": 3
}
```

**Example:**
```bash
curl -X POST http://localhost:8001/jobs/ \
  -H "Content-Type: application/json" \
  -d '{"id":"test-1","command":"echo Test Job"}'
```

#### Delete a Job
```http
DELETE /jobs/{job_id}
```

**Example:**
```bash
curl -X DELETE http://localhost:8001/jobs/test-job-123
```

#### Job State Endpoints

- `GET /jobs/pending` - List pending jobs
- `GET /jobs/completed` - List completed jobs
- `GET /jobs/failed` - List failed jobs
- `GET /jobs/dead` - List dead jobs (DLQ)
- `GET /jobs/processing` - List currently processing jobs

#### Health Check
```http
GET /health
```

**Example:**
```bash
curl http://localhost:8001/health
```

## 📁 Project Structure

```
flam_prj/
├── queuectl/
│   ├── __init__.py          # Package initialization
│   ├── models.py            # Job models and data structures
│   ├── storage.py           # SQLite storage layer
│   ├── config.py            # Configuration management
│   ├── worker.py            # Worker processes and job execution
│   ├── lock.py              # File-based locking mechanism
│   ├── cli.py               # CLI interface
│   ├── api.py               # REST API implementation
│   └── worker_runner.py     # Worker process runner
├── tests/
│   ├── __init__.py
│   └── run_all_tests.py     # Comprehensive test suite
├── run_workers.py           # Script to start multiple workers
├── stop_workers.py          # Script to stop all workers
├── TEST_RESULTS.md          # Latest test results
├── results.txt              # Raw test output
├── setup.py                 # Package setup
├── requirements.txt         # Dependencies
└── README.md                # This file
```

## 📝 License

This project is created as part of a backend developer internship assignment.

## 🎥 Demo

A working CLI demo video is available at: [Demo Link - Upload to Drive and add link here]

## ✅ Checklist

- [x] All required commands functional
- [x] Jobs persist after restart
- [x] Retry and backoff implemented correctly
- [x] DLQ operational
- [x] CLI user-friendly and documented
- [x] Code is modular and maintainable
- [x] Includes test script verifying main flows
- [x] Comprehensive README

---

**Note**: This is a minimal production-grade implementation. For production use at scale, consider:
- Distributed queue system (Redis, RabbitMQ, etc.)
- Database connection pooling
- Job priority queues
- Scheduled/delayed jobs
- Web dashboard for monitoring
- Metrics and observability

