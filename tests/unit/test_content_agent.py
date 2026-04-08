"""
Tests for Content Agent (US-027, US-028).

Covers:
  - Explain format generates structured Markdown
  - Example format generates worked example
  - Quiz generated with 3 questions
  - Cache key is deterministic
  - Different formats produce different content
  - All difficulty levels produce valid output
"""
import pytest
from packages.agents.base import AgentTaskMessage
from packages.agents.content import ContentAgent


def _msg(fmt: str = "explain", title: str = "Linear Regression", difficulty: int = 3) -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test",
        agent_name="content",
        task_type="generate_lesson",
        payload={
            "unit_id": "unit-001",
            "unit_title": title,
            "difficulty": difficulty,
            "format": fmt,
            "learner_background": "software engineer learning data science",
            "learner_goal": "ML Engineer",
            "profile_hash": "testhash123",
            "mode": "mock",
        },
    )


@pytest.mark.asyncio
async def test_explain_format_generates_markdown() -> None:
    agent = ContentAgent()
    result = await agent.run(_msg("explain"))
    body = result.output["body"]
    assert "# " in body  # has headings
    assert "Linear Regression" in body
    assert len(body) > 200


@pytest.mark.asyncio
async def test_example_format_generates_worked_example() -> None:
    agent = ContentAgent()
    result = await agent.run(_msg("example"))
    body = result.output["body"]
    assert "Step" in body or "step" in body
    assert "```" in body  # has code block
    assert "Linear Regression" in body


@pytest.mark.asyncio
async def test_quiz_generated_with_questions() -> None:
    agent = ContentAgent()
    result = await agent.run(_msg("explain"))
    quiz = result.output["quiz"]
    assert quiz is not None
    assert "questions" in quiz
    assert len(quiz["questions"]) == 3
    for q in quiz["questions"]:
        assert "id" in q
        assert "prompt" in q
        assert "options" in q
        assert len(q["options"]) == 4
        assert "correct_answer" in q
        assert "explanation" in q


@pytest.mark.asyncio
async def test_cache_key_is_deterministic() -> None:
    agent = ContentAgent()
    r1 = await agent.run(_msg("explain"))
    r2 = await agent.run(_msg("explain"))
    assert r1.output["cache_key"] == r2.output["cache_key"]


@pytest.mark.asyncio
async def test_different_formats_different_cache_keys() -> None:
    agent = ContentAgent()
    r1 = await agent.run(_msg("explain"))
    r2 = await agent.run(_msg("example"))
    assert r1.output["cache_key"] != r2.output["cache_key"]


@pytest.mark.asyncio
async def test_different_topics_different_content() -> None:
    agent = ContentAgent()
    r1 = await agent.run(_msg(title="Python Basics"))
    r2 = await agent.run(_msg(title="SQL Joins"))
    assert r1.output["body"] != r2.output["body"]


@pytest.mark.asyncio
async def test_all_difficulty_levels() -> None:
    agent = ContentAgent()
    for d in range(1, 6):
        result = await agent.run(_msg(difficulty=d))
        assert f"{d}/5" in result.output["body"]


@pytest.mark.asyncio
async def test_content_id_is_uuid() -> None:
    agent = ContentAgent()
    result = await agent.run(_msg())
    cid = result.output["content_id"]
    assert len(cid) == 36  # UUID format
    assert cid.count("-") == 4


@pytest.mark.asyncio
async def test_generated_at_present() -> None:
    agent = ContentAgent()
    result = await agent.run(_msg())
    assert "generated_at" in result.output
    assert "T" in result.output["generated_at"]  # ISO format
