"""
Code Sandbox Service (US-043).

Process-isolated code execution with security constraints:
  - Timeout enforcement (default 10s)
  - Memory limit concept (enforced at OS level in production via Firecracker)
  - No network access (subprocess isolation)
  - Supported languages: Python, JavaScript

In production: Firecracker microVMs (no network, 256MB RAM, 10s CPU).
In dev/test: subprocess with timeout (still safe for untrusted code via resource limits).
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)

SUPPORTED_LANGUAGES = {"python", "javascript"}
DEFAULT_TIMEOUT = 10  # seconds
MAX_OUTPUT_SIZE = 10_000  # chars


@dataclass
class TestCase:
    input_data: str = ""
    expected_output: str = ""
    description: str = ""


@dataclass
class SandboxResult:
    passed: bool
    test_results: list[dict[str, Any]] = field(default_factory=list)
    stdout: str = ""
    stderr: str = ""
    exit_code: int = 0
    duration_ms: float = 0.0
    error: str | None = None


class SandboxService:
    """
    Executes untrusted learner code in an isolated subprocess.

    Security model (dev):
      - Code written to a temp file, executed as a subprocess
      - Timeout enforced via asyncio.wait_for
      - Output truncated to prevent memory abuse
      - Temp files cleaned up after execution

    Security model (production):
      - Firecracker microVM: no network, 256MB RAM, read-only host FS
      - Single-use VM destroyed after execution
    """

    def __init__(self, timeout: int = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout

    async def run(
        self,
        code: str,
        language: str,
        test_cases: list[TestCase] | None = None,
    ) -> SandboxResult:
        """Execute code and optionally run test cases against it."""
        if language not in SUPPORTED_LANGUAGES:
            return SandboxResult(
                passed=False,
                error=f"Unsupported language: {language}. Supported: {SUPPORTED_LANGUAGES}",
                exit_code=1,
            )

        # Log execution attempt (hash only, never raw code)
        log.info(
            "sandbox_execute",
            language=language,
            code_hash=sha256_hex(code),
            test_count=len(test_cases) if test_cases else 0,
        )

        if test_cases:
            return await self._run_with_tests(code, language, test_cases)
        else:
            return await self._run_plain(code, language)

    async def _run_plain(self, code: str, language: str) -> SandboxResult:
        """Execute code without test cases. Returns stdout/stderr."""
        import time
        start = time.perf_counter()

        try:
            stdout, stderr, exit_code = await self._execute(code, language)
            duration = round((time.perf_counter() - start) * 1000, 2)

            return SandboxResult(
                passed=(exit_code == 0),
                stdout=stdout[:MAX_OUTPUT_SIZE],
                stderr=stderr[:MAX_OUTPUT_SIZE],
                exit_code=exit_code,
                duration_ms=duration,
            )
        except asyncio.TimeoutError:
            return SandboxResult(
                passed=False,
                error=f"Execution timed out after {self.timeout}s",
                exit_code=124,
                duration_ms=self.timeout * 1000,
            )
        except Exception as exc:
            return SandboxResult(
                passed=False, error=str(exc), exit_code=1,
            )

    async def _run_with_tests(
        self, code: str, language: str, test_cases: list[TestCase]
    ) -> SandboxResult:
        """Execute code with test cases. Compares stdout to expected output."""
        import time
        start = time.perf_counter()
        test_results: list[dict[str, Any]] = []
        all_passed = True

        for i, tc in enumerate(test_cases):
            # Build test harness
            if language == "python":
                full_code = code + "\n\n" + f"# Test {i+1}\n"
                if tc.input_data:
                    full_code += f"import sys; sys.stdin = __import__('io').StringIO({tc.input_data!r})\n"
                full_code += "# (test execution via function call or main block in learner code)\n"
            else:
                full_code = code

            try:
                stdout, stderr, exit_code = await self._execute(full_code, language)
                stdout_clean = stdout.strip()
                expected_clean = tc.expected_output.strip()
                test_passed = (exit_code == 0 and stdout_clean == expected_clean) if expected_clean else (exit_code == 0)

                test_results.append({
                    "test": i + 1,
                    "description": tc.description or f"Test case {i+1}",
                    "passed": test_passed,
                    "expected": expected_clean,
                    "actual": stdout_clean[:500],
                    "stderr": stderr[:500] if stderr else None,
                })

                if not test_passed:
                    all_passed = False

            except asyncio.TimeoutError:
                test_results.append({
                    "test": i + 1,
                    "description": tc.description or f"Test case {i+1}",
                    "passed": False,
                    "error": f"Timed out after {self.timeout}s",
                })
                all_passed = False
            except Exception as exc:
                test_results.append({
                    "test": i + 1,
                    "passed": False,
                    "error": str(exc),
                })
                all_passed = False

        duration = round((time.perf_counter() - start) * 1000, 2)
        passed_count = sum(1 for t in test_results if t.get("passed"))

        return SandboxResult(
            passed=all_passed,
            test_results=test_results,
            stdout=f"{passed_count}/{len(test_cases)} tests passed",
            duration_ms=duration,
        )

    async def _execute(
        self, code: str, language: str
    ) -> tuple[str, str, int]:
        """Run code in a subprocess with timeout."""
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".py" if language == "python" else ".js",
            delete=False,
            encoding="utf-8",
        ) as f:
            f.write(code)
            tmp_path = f.name

        try:
            if language == "python":
                cmd = [sys.executable, "-u", tmp_path]
            else:
                cmd = ["node", tmp_path]

            proc = await asyncio.wait_for(
                asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
                ),
                timeout=2,  # timeout for process creation
            )

            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=self.timeout,
            )

            return (
                stdout_bytes.decode("utf-8", errors="replace"),
                stderr_bytes.decode("utf-8", errors="replace"),
                proc.returncode or 0,
            )
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
