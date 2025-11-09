"""Configuration management."""

import json
import os
from typing import Any, Optional
from pathlib import Path


class Config:
    """Configuration manager with file-based persistence."""

    DEFAULT_CONFIG = {
        "max_retries": 3,
        "backoff_base": 2,
        "worker_count": 1,
        "job_timeout": None,  # None means no timeout
    }

    def __init__(self, config_path: str = "queuectl_config.json"):
        """Initialize configuration."""
        self.config_path = config_path
        self._config = self._load_config()

    def _load_config(self) -> dict:
        """Load configuration from file or create default."""
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                    # Merge with defaults to ensure all keys exist
                    merged = self.DEFAULT_CONFIG.copy()
                    merged.update(config)
                    return merged
            except (json.JSONDecodeError, IOError):
                return self.DEFAULT_CONFIG.copy()
        else:
            return self.DEFAULT_CONFIG.copy()

    def _save_config(self):
        """Save configuration to file."""
        with open(self.config_path, 'w') as f:
            json.dump(self._config, f, indent=2)

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self._config.get(key, default)

    def set(self, key: str, value: Any):
        """Set configuration value."""
        if key in self.DEFAULT_CONFIG:
            # Type validation
            if key == "max_retries" or key == "worker_count":
                value = int(value)
            elif key == "backoff_base":
                value = float(value)
            elif key == "job_timeout":
                value = int(value) if value is not None else None
            
            self._config[key] = value
            self._save_config()
        else:
            raise ValueError(f"Unknown configuration key: {key}")

    def get_all(self) -> dict:
        """Get all configuration values."""
        return self._config.copy()

