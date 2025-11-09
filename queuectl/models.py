"""Job models and data structures."""

from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum
from typing import Optional
import json


class JobState(Enum):
    """Job state enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD = "dead"


@dataclass
class Job:
    """Job data structure."""
    id: str
    command: str
    state: str = JobState.PENDING.value
    attempts: int = 0
    max_retries: int = 3
    created_at: str = None
    updated_at: str = None
    next_retry_at: Optional[str] = None
    error_message: Optional[str] = None
    exit_code: Optional[int] = None
    output: Optional[str] = None

    def __post_init__(self):
        """Initialize timestamps if not provided."""
        now = datetime.utcnow().isoformat() + "Z"
        if self.created_at is None:
            self.created_at = now
        if self.updated_at is None:
            self.updated_at = now

    def to_dict(self) -> dict:
        """Convert job to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Job":
        """Create job from dictionary."""
        return cls(**data)

    def to_json(self) -> str:
        """Convert job to JSON string."""
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "Job":
        """Create job from JSON string."""
        data = json.loads(json_str)
        return cls.from_dict(data)

    def update_state(self, new_state: JobState, error_message: Optional[str] = None):
        """Update job state and timestamp."""
        self.state = new_state.value
        self.updated_at = datetime.utcnow().isoformat() + "Z"
        if error_message:
            self.error_message = error_message

    def increment_attempts(self):
        """Increment attempt counter."""
        self.attempts += 1
        self.updated_at = datetime.utcnow().isoformat() + "Z"

    def should_retry(self) -> bool:
        """Check if job should be retried."""
        return (
            self.state == JobState.FAILED.value
            and self.attempts < self.max_retries
        )

    def should_move_to_dlq(self) -> bool:
        """Check if job should be moved to DLQ."""
        return (
            self.state == JobState.FAILED.value
            and self.attempts >= self.max_retries
        )

