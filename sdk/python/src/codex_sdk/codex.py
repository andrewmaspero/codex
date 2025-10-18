"""
Main Codex class for interacting with the Codex agent.
"""

from typing import Optional

from .exec import CodexExec
from .options import CodexOptions, ThreadOptions
from .thread import Thread


class Codex:
    """
    Codex is the main class for interacting with the Codex agent.

    Use the start_thread() method to start a new thread or resume_thread() to resume a previously started thread.
    """

    def __init__(self, options: Optional[CodexOptions] = None):
        if options is None:
            options = CodexOptions()

        self._exec = CodexExec(options.codex_path_override)
        self._options = options

    def start_thread(self, options: Optional[ThreadOptions] = None) -> Thread:
        """
        Starts a new conversation with an agent.

        Args:
            options: Optional thread configuration options

        Returns:
            A new thread instance
        """
        if options is None:
            options = ThreadOptions()

        return Thread(self._exec, self._options, options)

    def resume_thread(
        self, thread_id: str, options: Optional[ThreadOptions] = None
    ) -> Thread:
        """
        Resumes a conversation with an agent based on the thread id.
        Threads are persisted in ~/.codex/sessions.

        Args:
            thread_id: The id of the thread to resume
            options: Optional thread configuration options

        Returns:
            A new thread instance
        """
        if options is None:
            options = ThreadOptions()

        return Thread(self._exec, self._options, options, thread_id)
