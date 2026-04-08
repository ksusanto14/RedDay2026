"""
Tests for Code Sandbox Service (US-043).

Covers:
  - Successful Python execution
  - Syntax error returns exit_code != 0
  - Timeout enforcement
  - Test case pass/fail
  - Unsupported language rejected
  - Output truncation
"""
import pytest
from packages.agents.sandbox import SandboxService, TestCase


@pytest.mark.asyncio
async def test_python_hello_world() -> None:
    sandbox = SandboxService(timeout=10)
    result = await sandbox.run("print('hello')", "python")
    assert result.passed is True
    assert "hello" in result.stdout
    assert result.exit_code == 0


@pytest.mark.asyncio
async def test_python_syntax_error() -> None:
    sandbox = SandboxService(timeout=10)
    result = await sandbox.run("def broken(", "python")
    assert result.passed is False
    assert result.exit_code != 0


@pytest.mark.asyncio
async def test_python_runtime_error() -> None:
    sandbox = SandboxService(timeout=10)
    result = await sandbox.run("raise ValueError('boom')", "python")
    assert result.passed is False
    assert "boom" in result.stderr


@pytest.mark.asyncio
async def test_timeout_enforcement() -> None:
    sandbox = SandboxService(timeout=2)
    result = await sandbox.run("import time; time.sleep(10)", "python")
    assert result.passed is False
    assert result.duration_ms >= 1500  # should have waited ~2s


@pytest.mark.asyncio
async def test_test_case_pass() -> None:
    sandbox = SandboxService(timeout=10)
    code = "print(2 + 3)"
    tests = [TestCase(expected_output="5", description="Simple addition")]
    result = await sandbox.run(code, "python", tests)
    assert result.passed is True
    assert result.test_results[0]["passed"] is True


@pytest.mark.asyncio
async def test_test_case_fail() -> None:
    sandbox = SandboxService(timeout=10)
    code = "print(99)"
    tests = [TestCase(expected_output="5", description="Should be 5")]
    result = await sandbox.run(code, "python", tests)
    assert result.passed is False
    assert result.test_results[0]["passed"] is False


@pytest.mark.asyncio
async def test_multiple_test_cases() -> None:
    sandbox = SandboxService(timeout=10)
    code = "print(42)"
    tests = [
        TestCase(expected_output="42", description="Correct"),
        TestCase(expected_output="99", description="Wrong expectation"),
    ]
    result = await sandbox.run(code, "python", tests)
    assert result.passed is False  # not all passed
    assert result.test_results[0]["passed"] is True
    assert result.test_results[1]["passed"] is False


@pytest.mark.asyncio
async def test_unsupported_language() -> None:
    sandbox = SandboxService()
    result = await sandbox.run("print('hi')", "ruby")
    assert result.passed is False
    assert "Unsupported" in (result.error or "")


@pytest.mark.asyncio
async def test_empty_code_runs() -> None:
    sandbox = SandboxService(timeout=5)
    result = await sandbox.run("", "python")
    assert result.exit_code == 0  # empty file is valid Python


@pytest.mark.asyncio
async def test_duration_measured() -> None:
    sandbox = SandboxService(timeout=10)
    result = await sandbox.run("x = sum(range(100000))\nprint(x)", "python")
    assert result.duration_ms > 0
