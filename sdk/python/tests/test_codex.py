"""
Basic tests for the Codex Python SDK.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from codex_sdk import Codex, CodexOptions, ThreadOptions, TurnOptions
from codex_sdk.events import ThreadStartedEvent, TurnCompletedEvent, Usage
from codex_sdk.items import AgentMessageItem


class TestCodex:
    """Test cases for the Codex class."""

    def test_codex_initialization(self):
        """Test that Codex can be initialized with default options."""
        codex = Codex()
        assert codex is not None

    def test_codex_initialization_with_options(self):
        """Test that Codex can be initialized with custom options."""
        options = CodexOptions(base_url="https://api.example.com", api_key="test-key")
        codex = Codex(options)
        assert codex is not None

    def test_start_thread(self):
        """Test that start_thread returns a Thread instance."""
        codex = Codex()
        thread = codex.start_thread()
        assert thread is not None
        assert hasattr(thread, "run")
        assert hasattr(thread, "run_streamed")

    def test_start_thread_with_options(self):
        """Test that start_thread accepts ThreadOptions."""
        codex = Codex()
        options = ThreadOptions(model="gpt-4", working_directory="/tmp")
        thread = codex.start_thread(options)
        assert thread is not None

    def test_resume_thread(self):
        """Test that resume_thread returns a Thread instance."""
        codex = Codex()
        thread = codex.resume_thread("test-thread-id")
        assert thread is not None
        assert hasattr(thread, "run")
        assert hasattr(thread, "run_streamed")


class TestThread:
    """Test cases for the Thread class."""

    @pytest.fixture
    def mock_exec(self):
        """Create a mock CodexExec instance."""
        mock = AsyncMock()
        mock.run = self._mock_run_generator
        return mock

    def _mock_run_generator(self, args):
        """Create a mock async generator for exec.run."""

        async def generator():
            # Mock thread started event
            yield '{"type": "thread.started", "thread_id": "test-thread-123"}'
            # Mock turn started event
            yield '{"type": "turn.started"}'
            # Mock item completed event
            yield '{"type": "item.completed", "item": {"id": "item-1", "type": "agent_message", "text": "Hello, World!"}}'
            # Mock turn completed event
            yield '{"type": "turn.completed", "usage": {"input_tokens": 10, "cached_input_tokens": 0, "output_tokens": 5}}'

        return generator()

    @pytest.mark.asyncio
    async def test_run_basic(self, mock_exec):
        """Test basic run functionality."""
        from codex_sdk.thread import Thread

        options = CodexOptions()
        thread_options = ThreadOptions()

        thread = Thread(mock_exec, options, thread_options)

        turn = await thread.run("Test input")

        assert turn is not None
        assert turn.final_response == "Hello, World!"
        assert len(turn.items) == 1
        assert turn.items[0].type == "agent_message"
        assert turn.usage is not None
        assert turn.usage.input_tokens == 10
        assert turn.usage.output_tokens == 5

    @pytest.mark.asyncio
    async def test_run_streamed(self, mock_exec):
        """Test streaming run functionality."""
        from codex_sdk.thread import Thread

        options = CodexOptions()
        thread_options = ThreadOptions()

        thread = Thread(mock_exec, options, thread_options)

        result = await thread.run_streamed("Test input")

        events = []
        async for event in result.events:
            events.append(event)

        assert len(events) == 4
        assert events[0].type == "thread.started"
        assert events[0].thread_id == "test-thread-123"
        assert events[1].type == "turn.started"
        assert events[2].type == "item.completed"
        assert events[3].type == "turn.completed"


class TestOptions:
    """Test cases for option classes."""

    def test_codex_options(self):
        """Test CodexOptions initialization."""
        options = CodexOptions(
            codex_path_override="/custom/path",
            base_url="https://api.example.com",
            api_key="test-key",
        )

        assert options.codex_path_override == "/custom/path"
        assert options.base_url == "https://api.example.com"
        assert options.api_key == "test-key"

    def test_thread_options(self):
        """Test ThreadOptions initialization."""
        options = ThreadOptions(
            model="gpt-4",
            sandbox_mode="read-only",
            working_directory="/tmp",
            skip_git_repo_check=True,
        )

        assert options.model == "gpt-4"
        assert options.sandbox_mode == "read-only"
        assert options.working_directory == "/tmp"
        assert options.skip_git_repo_check is True

    def test_turn_options(self):
        """Test TurnOptions initialization."""
        schema = {"type": "object", "properties": {"test": {"type": "string"}}}
        options = TurnOptions(output_schema=schema)

        assert options.output_schema == schema


if __name__ == "__main__":
    pytest.main([__file__])
