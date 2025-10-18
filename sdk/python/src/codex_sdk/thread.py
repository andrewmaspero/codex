"""
Thread class for managing conversations with the Codex agent.
"""

import json
from dataclasses import dataclass
from typing import Any, AsyncGenerator, List, Optional

from .events import ThreadError, ThreadEvent, Usage
from .exec import CodexExec, create_output_schema_file
from .items import ThreadItem
from .options import CodexOptions, ThreadOptions, TurnOptions


@dataclass
class Turn:
    """Completed turn."""

    items: List[ThreadItem]
    final_response: str
    usage: Optional[Usage]


# Alias for Turn to describe the result of run()
RunResult = Turn


@dataclass
class StreamedTurn:
    """The result of the runStreamed method."""

    events: AsyncGenerator[ThreadEvent, None]


# Alias for StreamedTurn to describe the result of runStreamed()
RunStreamedResult = StreamedTurn


class Thread:
    """Represents a thread of conversation with the agent. One thread can have multiple consecutive turns."""

    def __init__(
        self,
        exec: CodexExec,
        options: CodexOptions,
        thread_options: ThreadOptions,
        thread_id: Optional[str] = None,
    ):
        self._exec = exec
        self._options = options
        self._id = thread_id
        self._thread_options = thread_options

    @property
    def id(self) -> Optional[str]:
        """Returns the ID of the thread. Populated after the first turn starts."""
        return self._id

    async def run_streamed(
        self, input: str, turn_options: TurnOptions = None
    ) -> RunStreamedResult:
        """Provides the input to the agent and streams events as they are produced during the turn."""
        if turn_options is None:
            turn_options = TurnOptions()

        return StreamedTurn(events=self._run_streamed_internal(input, turn_options))

    async def _run_streamed_internal(
        self, input: str, turn_options: TurnOptions
    ) -> AsyncGenerator[ThreadEvent, None]:
        """Internal method for streaming events."""
        schema_path, cleanup = await create_output_schema_file(
            turn_options.output_schema
        )

        try:
            args = {
                "input": input,
                "base_url": self._options.base_url,
                "api_key": self._options.api_key,
                "thread_id": self._id,
                "model": self._thread_options.model,
                "sandbox_mode": self._thread_options.sandbox_mode,
                "working_directory": self._thread_options.working_directory,
                "skip_git_repo_check": self._thread_options.skip_git_repo_check,
                "output_schema_file": schema_path,
            }

            async for line in self._exec.run(args):
                try:
                    parsed = json.loads(line)
                    # Convert dict to appropriate event type based on type field
                    event = self._parse_event(parsed)
                    if event.type == "thread.started":
                        self._id = event.thread_id
                    yield event
                except json.JSONDecodeError as e:
                    raise ValueError(f"Failed to parse item: {line}") from e
        finally:
            cleanup()

    def _parse_event(self, data: dict) -> ThreadEvent:
        """Parse a JSON event into the appropriate ThreadEvent type."""
        from .events import (
            ItemCompletedEvent,
            ItemStartedEvent,
            ItemUpdatedEvent,
            ThreadError,
            ThreadErrorEvent,
            ThreadStartedEvent,
            TurnCompletedEvent,
            TurnFailedEvent,
            TurnStartedEvent,
            Usage,
        )
        from .items import ThreadItem

        event_type = data.get("type")

        if event_type == "thread.started":
            return ThreadStartedEvent(
                type="thread.started", thread_id=data["thread_id"]
            )
        elif event_type == "turn.started":
            return TurnStartedEvent(type="turn.started")
        elif event_type == "turn.completed":
            usage_data = data["usage"]
            usage = Usage(
                input_tokens=usage_data["input_tokens"],
                cached_input_tokens=usage_data["cached_input_tokens"],
                output_tokens=usage_data["output_tokens"],
            )
            return TurnCompletedEvent(type="turn.completed", usage=usage)
        elif event_type == "turn.failed":
            error_data = data["error"]
            error = ThreadError(message=error_data["message"])
            return TurnFailedEvent(type="turn.failed", error=error)
        elif event_type == "item.started":
            return ItemStartedEvent(
                type="item.started", item=self._parse_item(data["item"])
            )
        elif event_type == "item.updated":
            return ItemUpdatedEvent(
                type="item.updated", item=self._parse_item(data["item"])
            )
        elif event_type == "item.completed":
            return ItemCompletedEvent(
                type="item.completed", item=self._parse_item(data["item"])
            )
        elif event_type == "error":
            return ThreadErrorEvent(type="error", message=data["message"])
        else:
            raise ValueError(f"Unknown event type: {event_type}")

    def _parse_item(self, data: dict) -> ThreadItem:
        """Parse a JSON item into the appropriate ThreadItem type."""
        from .items import (
            AgentMessageItem,
            CommandExecutionItem,
            ErrorItem,
            FileChangeItem,
            FileUpdateChange,
            McpToolCallItem,
            ReasoningItem,
            TodoItem,
            TodoListItem,
            WebSearchItem,
        )

        item_type = data.get("type")

        if item_type == "agent_message":
            return AgentMessageItem(
                id=data["id"], type="agent_message", text=data["text"]
            )
        elif item_type == "reasoning":
            return ReasoningItem(id=data["id"], type="reasoning", text=data["text"])
        elif item_type == "command_execution":
            return CommandExecutionItem(
                id=data["id"],
                type="command_execution",
                command=data["command"],
                aggregated_output=data["aggregated_output"],
                exit_code=data.get("exit_code"),
                status=data["status"],
            )
        elif item_type == "file_change":
            changes = [
                FileUpdateChange(path=change["path"], kind=change["kind"])
                for change in data["changes"]
            ]
            return FileChangeItem(
                id=data["id"],
                type="file_change",
                changes=changes,
                status=data["status"],
            )
        elif item_type == "mcp_tool_call":
            return McpToolCallItem(
                id=data["id"],
                type="mcp_tool_call",
                server=data["server"],
                tool=data["tool"],
                status=data["status"],
            )
        elif item_type == "web_search":
            return WebSearchItem(id=data["id"], type="web_search", query=data["query"])
        elif item_type == "todo_list":
            items = [
                TodoItem(text=item["text"], completed=item["completed"])
                for item in data["items"]
            ]
            return TodoListItem(id=data["id"], type="todo_list", items=items)
        elif item_type == "error":
            return ErrorItem(id=data["id"], type="error", message=data["message"])
        else:
            raise ValueError(f"Unknown item type: {item_type}")

    async def run(self, input: str, turn_options: TurnOptions = None) -> Turn:
        """Provides the input to the agent and returns the completed turn."""
        if turn_options is None:
            turn_options = TurnOptions()

        items: List[ThreadItem] = []
        final_response: str = ""
        usage: Optional[Usage] = None
        turn_failure: Optional[ThreadError] = None

        async for event in self._run_streamed_internal(input, turn_options):
            if event.type == "item.completed":
                if event.item.type == "agent_message":
                    final_response = event.item.text
                items.append(event.item)
            elif event.type == "turn.completed":
                usage = event.usage
            elif event.type == "turn.failed":
                turn_failure = event.error
                break

        if turn_failure:
            raise RuntimeError(turn_failure.message)

        return Turn(items=items, final_response=final_response, usage=usage)
