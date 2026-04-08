"""
Code sandbox router (US-043).

Endpoints:
  POST /v1/sandbox/run  — execute learner code in an isolated sandbox
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from apps.api.middleware.auth import CurrentUser, get_current_user
from packages.agents.prompt_guard import screen
from packages.agents.sandbox import SandboxService, SandboxResult, TestCase
from packages.shared.logging import get_logger

log = get_logger(__name__)
router = APIRouter(prefix="/v1/sandbox", tags=["sandbox"])


class SandboxTestCase(BaseModel):
    input_data: str = ""
    expected_output: str = ""
    description: str = ""


class RunCodeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=50_000)
    language: str = Field(..., pattern="^(python|javascript)$")
    test_cases: list[SandboxTestCase] = Field(default_factory=list)


class TestResultItem(BaseModel):
    test: int
    description: str = ""
    passed: bool
    expected: str = ""
    actual: str = ""
    error: str | None = None


class RunCodeResponse(BaseModel):
    passed: bool
    test_results: list[TestResultItem]
    stdout: str
    stderr: str = ""
    exit_code: int = 0
    duration_ms: float = 0.0
    error: str | None = None


@router.post(
    "/run",
    response_model=RunCodeResponse,
    summary="Execute code in sandbox",
)
async def run_code(
    body: RunCodeRequest,
    user: CurrentUser = Depends(get_current_user),
):
    sandbox = SandboxService(timeout=10)

    test_cases = [
        TestCase(
            input_data=tc.input_data,
            expected_output=tc.expected_output,
            description=tc.description,
        )
        for tc in body.test_cases
    ] if body.test_cases else None

    result = await sandbox.run(body.code, body.language, test_cases)

    return RunCodeResponse(
        passed=result.passed,
        test_results=[
            TestResultItem(**{k: v for k, v in tr.items() if k in TestResultItem.model_fields})
            for tr in result.test_results
        ],
        stdout=result.stdout,
        stderr=result.stderr,
        exit_code=result.exit_code,
        duration_ms=result.duration_ms,
        error=result.error,
    )
