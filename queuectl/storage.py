"""Persistent storage for jobs using SQLite."""

import sqlite3
import json
import os
from typing import List, Optional
from datetime import datetime
from .models import Job, JobState


class JobStorage:
    """SQLite-based job storage."""

    def __init__(self, db_path: str = "queuectl.db"):
        """Initialize storage with database path."""
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                command TEXT NOT NULL,
                state TEXT NOT NULL,
                attempts INTEGER DEFAULT 0,
                max_retries INTEGER DEFAULT 3,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                next_retry_at TEXT,
                error_message TEXT,
                exit_code INTEGER,
                output TEXT
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_state ON jobs(state)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_next_retry_at ON jobs(next_retry_at)
        """)
        
        conn.commit()
        conn.close()

    def _job_from_row(self, row: tuple) -> Job:
        """Convert database row to Job object."""
        return Job(
            id=row[0],
            command=row[1],
            state=row[2],
            attempts=row[3],
            max_retries=row[4],
            created_at=row[5],
            updated_at=row[6],
            next_retry_at=row[7],
            error_message=row[8],
            exit_code=row[9],
            output=row[10]
        )

    def add_job(self, job: Job) -> bool:
        """Add a new job to storage."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute("""
                INSERT INTO jobs (
                    id, command, state, attempts, max_retries,
                    created_at, updated_at, next_retry_at,
                    error_message, exit_code, output
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                job.id, job.command, job.state, job.attempts, job.max_retries,
                job.created_at, job.updated_at, job.next_retry_at,
                job.error_message, job.exit_code, job.output
            ))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def get_job(self, job_id: str) -> Optional[Job]:
        """Get a job by ID."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return self._job_from_row(row)
        return None

    def update_job(self, job: Job) -> bool:
        """Update an existing job."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE jobs SET
                command = ?, state = ?, attempts = ?, max_retries = ?,
                created_at = ?, updated_at = ?, next_retry_at = ?,
                error_message = ?, exit_code = ?, output = ?
            WHERE id = ?
        """, (
            job.command, job.state, job.attempts, job.max_retries,
            job.created_at, job.updated_at, job.next_retry_at,
            job.error_message, job.exit_code, job.output, job.id
        ))
        
        success = cursor.rowcount > 0
        conn.commit()
        conn.close()
        
        return success

    def get_jobs_by_state(self, state: str) -> List[Job]:
        """Get all jobs with a specific state."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs WHERE state = ? ORDER BY created_at", (state,))
        rows = cursor.fetchall()
        conn.close()
        
        return [self._job_from_row(row) for row in rows]

    def get_pending_jobs(self, limit: int = 1) -> List[Job]:
        """Get pending jobs ready for processing (not scheduled for future retry)."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        now = datetime.utcnow().isoformat() + "Z"
        cursor.execute("""
            SELECT * FROM jobs 
            WHERE state = ? 
            AND (next_retry_at IS NULL OR next_retry_at <= ?)
            ORDER BY created_at
            LIMIT ?
        """, (JobState.PENDING.value, now, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [self._job_from_row(row) for row in rows]

    def get_failed_jobs_ready_for_retry(self, limit: int = 1) -> List[Job]:
        """Get failed jobs ready for retry."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        now = datetime.utcnow().isoformat() + "Z"
        cursor.execute("""
            SELECT * FROM jobs 
            WHERE state = ? 
            AND attempts < max_retries
            AND (next_retry_at IS NULL OR next_retry_at <= ?)
            ORDER BY next_retry_at, created_at
            LIMIT ?
        """, (JobState.FAILED.value, now, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        return [self._job_from_row(row) for row in rows]

    def get_all_jobs(self) -> List[Job]:
        """Get all jobs."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM jobs ORDER BY created_at DESC")
        rows = cursor.fetchall()
        conn.close()
        
        return [self._job_from_row(row) for row in rows]

    def get_stats(self) -> dict:
        """Get statistics about jobs."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        stats = {}
        for state in JobState:
            cursor.execute("SELECT COUNT(*) FROM jobs WHERE state = ?", (state.value,))
            stats[state.value] = cursor.fetchone()[0]
        
        conn.close()
        return stats

    def delete_job(self, job_id: str) -> bool:
        """Delete a job."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        success = cursor.rowcount > 0
        conn.commit()
        conn.close()
        
        return success

