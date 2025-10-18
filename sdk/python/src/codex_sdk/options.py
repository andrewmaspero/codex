"""
Configuration options for the Codex SDK.
"""

from dataclasses import dataclass
from typing import Any, Literal, Optional

ApprovalMode = Literal["never", "on-request", "on-failure", "untrusted"]

SandboxMode = Literal["read-only", "workspace-write", "danger-full-access"]


@dataclass
class CodexOptions:
    """Options for configuring the Codex client."""

    # Override the path to the codex binary
    codex_path_override: Optional[str] = None

    # Base URL for the API
    base_url: Optional[str] = None

    # API key for authentication
    api_key: Optional[str] = None


@dataclass
class ThreadOptions:
    """Options for configuring a thread."""

    # Model to use for the thread
    model: Optional[str] = None

    # Sandbox mode for the thread
    sandbox_mode: Optional[SandboxMode] = None

    # Working directory for the thread
    working_directory: Optional[str] = None

    # Skip Git repository check
    skip_git_repo_check: Optional[bool] = None


@dataclass
class TurnOptions:
    """Options for configuring a turn."""

    # JSON schema describing the expected agent output
    output_schema: Optional[Any] = None
