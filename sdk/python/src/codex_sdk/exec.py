"""
Execution module for spawning and communicating with the Codex CLI.
"""

import asyncio
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, Optional

from .options import SandboxMode


class CodexExec:
    """Handles spawning and communication with the Codex CLI."""

    def __init__(self, executable_path: Optional[str] = None):
        self.executable_path = executable_path or self._find_codex_path()

    def _find_codex_path(self) -> str:
        """Find the path to the codex binary based on platform."""
        system = platform.system().lower()
        machine = platform.machine().lower()

        # Map platform to target triple
        target_triple = None
        if system == "linux":
            if machine in ["x86_64", "amd64"]:
                target_triple = "x86_64-unknown-linux-musl"
            elif machine in ["aarch64", "arm64"]:
                target_triple = "aarch64-unknown-linux-musl"
        elif system == "darwin":
            if machine in ["x86_64", "amd64"]:
                target_triple = "x86_64-apple-darwin"
            elif machine in ["aarch64", "arm64"]:
                target_triple = "aarch64-apple-darwin"
        elif system == "windows":
            if machine in ["x86_64", "amd64"]:
                target_triple = "x86_64-pc-windows-msvc"
            elif machine in ["aarch64", "arm64"]:
                target_triple = "aarch64-pc-windows-msvc"

        if not target_triple:
            raise RuntimeError(f"Unsupported platform: {system} ({machine})")

        # Get the directory of this module
        module_dir = Path(__file__).parent
        vendor_root = module_dir / "vendor"
        arch_root = vendor_root / target_triple
        binary_name = "codex.exe" if system == "windows" else "codex"
        binary_path = arch_root / "codex" / binary_name

        return str(binary_path)

    async def run(self, args: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """Run the codex CLI with the given arguments and yield output lines."""
        command_args = ["exec", "--experimental-json"]

        if args.get("model"):
            command_args.extend(["--model", args["model"]])

        if args.get("sandbox_mode"):
            command_args.extend(["--sandbox", args["sandbox_mode"]])

        if args.get("working_directory"):
            command_args.extend(["--cd", args["working_directory"]])

        if args.get("skip_git_repo_check"):
            command_args.append("--skip-git-repo-check")

        if args.get("output_schema_file"):
            command_args.extend(["--output-schema", args["output_schema_file"]])

        if args.get("thread_id"):
            command_args.extend(["resume", args["thread_id"]])

        # Set up environment variables
        env = os.environ.copy()
        env["CODEX_INTERNAL_ORIGINATOR_OVERRIDE"] = "codex_sdk_python"

        if args.get("base_url"):
            env["OPENAI_BASE_URL"] = args["base_url"]

        if args.get("api_key"):
            env["CODEX_API_KEY"] = args["api_key"]

        # Start the process
        process = await asyncio.create_subprocess_exec(
            self.executable_path,
            *command_args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )

        try:
            # Send input to stdin
            if process.stdin:
                process.stdin.write(args["input"].encode("utf-8"))
                await process.stdin.drain()
                process.stdin.close()

            # Read output line by line
            if process.stdout:
                while True:
                    line = await process.stdout.readline()
                    if not line:
                        break
                    yield line.decode("utf-8").rstrip("\n\r")

            # Wait for process to complete
            return_code = await process.wait()

            if return_code != 0:
                stderr_output = ""
                if process.stderr:
                    stderr_data = await process.stderr.read()
                    stderr_output = stderr_data.decode("utf-8")
                raise RuntimeError(
                    f"Codex Exec exited with code {return_code}: {stderr_output}"
                )

        finally:
            # Clean up the process
            if process.returncode is None:
                process.terminate()
                try:
                    await asyncio.wait_for(process.wait(), timeout=5.0)
                except asyncio.TimeoutError:
                    process.kill()
                    await process.wait()


async def create_output_schema_file(
    schema: Optional[Any],
) -> tuple[Optional[str], callable]:
    """Create a temporary file for the output schema and return cleanup function."""
    if schema is None:
        return None, lambda: None

    if not isinstance(schema, dict):
        raise ValueError("output_schema must be a plain JSON object")

    # Create temporary file
    temp_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
    try:
        json.dump(schema, temp_file)
        temp_file.close()

        def cleanup():
            try:
                os.unlink(temp_file.name)
            except OSError:
                pass  # Ignore cleanup errors

        return temp_file.name, cleanup
    except Exception:
        temp_file.close()
        try:
            os.unlink(temp_file.name)
        except OSError:
            pass
        raise
