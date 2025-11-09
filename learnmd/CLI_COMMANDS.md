# QueueCTL CLI Commands

## Enqueue Jobs

```bash
# Adds a new job to the queue with status "pending"
python -m queuectl.cli enqueue '{"id":"job1","command":"echo Hello World"}'

# Reads job JSON from a file and adds it to the queue
python -m queuectl.cli enqueue --file job.json

# Same as --file, shorthand version
python -m queuectl.cli enqueue -f job.json

# Reads job JSON from stdin and adds it to the queue
echo '{"id":"job1","command":"echo Hello World"}' | python -m queuectl.cli enqueue --stdin

# Adds a simple job to the queue
python -m queuectl.cli enqueue '{"id":"simple-job","command":"echo Hello"}'

# Adds a job with custom max_retries value
python -m queuectl.cli enqueue '{"id":"retry-job","command":"python script.py","max_retries":5}'

# Adds a job with complex command (multiple commands chained)
python -m queuectl.cli enqueue '{"id":"complex-job","command":"cd /tmp && ls -la && echo done"}'

# Adds a job that runs a Python script
python -m queuectl.cli enqueue '{"id":"python-job","command":"python my_script.py"}'

# Adds a job that uses environment variables
python -m queuectl.cli enqueue '{"id":"env-job","command":"echo $HOME"}'
```

## Worker Management

```bash
# Starts 1 worker process to process jobs from the queue
python -m queuectl.cli worker start

# Starts 3 worker processes to process jobs in parallel
python -m queuectl.cli worker start --count 3

# Starts 5 worker processes for high throughput
python -m queuectl.cli worker start --count 5

# Stops all running worker processes (workers finish current job before stopping)
python -m queuectl.cli worker stop
```

## Status & Listing

```bash
# Shows system status: active workers count and job statistics by state
python -m queuectl.cli status

# Lists all jobs in the system with their state, attempts, and command
python -m queuectl.cli list

# Lists only jobs with "pending" state (waiting to be processed)
python -m queuectl.cli list --state pending

# Lists only jobs currently being processed by workers
python -m queuectl.cli list --state processing

# Lists only jobs that completed successfully
python -m queuectl.cli list --state completed

# Lists only jobs that failed but may be retried
python -m queuectl.cli list --state failed

# Lists only jobs in Dead Letter Queue (exceeded max retries)
python -m queuectl.cli list --state dead
```

## Dead Letter Queue (DLQ)

```bash
# Lists all jobs in the Dead Letter Queue with detailed information
python -m queuectl.cli dlq list

# Moves a job from DLQ back to pending state and resets its attempts counter
python -m queuectl.cli dlq retry failed-job-123
```

## Configuration

```bash
# Displays all current configuration values
python -m queuectl.cli config get

# Displays the value of max_retries configuration
python -m queuectl.cli config get --key max_retries

# Displays the value of backoff_base configuration
python -m queuectl.cli config get --key backoff_base

# Displays the value of worker_count configuration
python -m queuectl.cli config get --key worker_count

# Displays the value of job_timeout configuration
python -m queuectl.cli config get --key job_timeout

# Sets max_retries to 5 (default maximum retry attempts for new jobs)
python -m queuectl.cli config set max_retries 5

# Sets backoff_base to 2.5 (exponential backoff multiplier)
python -m queuectl.cli config set backoff_base 2.5

# Sets worker_count to 4 (default number of workers)
python -m queuectl.cli config set worker_count 4

# Sets job_timeout to 300 seconds (job execution timeout)
python -m queuectl.cli config set job_timeout 300
```

## Help

```bash
# Displays main help message with all available commands
python -m queuectl.cli --help

# Same as --help, shorthand version
python -m queuectl.cli -h

# Displays help for the enqueue command
python -m queuectl.cli enqueue --help

# Displays help for the worker command
python -m queuectl.cli worker --help

# Displays help for the dlq command
python -m queuectl.cli dlq --help

# Displays help for the config command
python -m queuectl.cli config --help
```
