"""
Tests for Intake Agent (US-018).

Covers:
  - Mock interview progression (3 turns)
  - Profile generation with scored competency nodes
  - All 3 domains produce valid profiles
  - JSON profile extraction from text
"""
import pytest
from typing import Any

from packages.agents.base import AgentTaskMessage
from packages.agents.intake import IntakeAgent


def _msg(conversation: list[dict] | None = None, user_message: str = "", domain: str = "software_engineering") -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test-session",
        agent_name="intake",
        task_type="interview",
        payload={
            "conversation_history": conversation or [],
            "user_message": user_message,
            "domain": domain,
            "mode": "mock",
        },
    )


@pytest.mark.asyncio
async def test_first_turn_asks_question() -> None:
    agent = IntakeAgent()
    result = await agent.run(_msg())
    output = result.output
    assert output["interview_complete"] is False
    assert output["profile"] is None
    assert len(output["response"]) > 20


@pytest.mark.asyncio
async def test_second_turn_continues_interview() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Welcome! Tell me about your background."},
        {"role": "user", "content": "I'm a software engineer with 3 years of Python experience."},
    ]
    result = await agent.run(_msg(conversation, "I know arrays and loops well."))
    output = result.output
    assert output["interview_complete"] is False
    assert "question" in output["response"].lower() or "?" in output["response"]


@pytest.mark.asyncio
async def test_third_turn_completes_with_profile() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Welcome!"},
        {"role": "user", "content": "Background info"},
        {"role": "assistant", "content": "Follow-up question"},
        {"role": "user", "content": "More details about my skills"},
    ]
    result = await agent.run(_msg(conversation, "I'm comfortable with basics, not OOP."))
    output = result.output
    assert output["interview_complete"] is True
    assert output["profile"] is not None


@pytest.mark.asyncio
async def test_profile_has_competency_nodes() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Q1"},
        {"role": "user", "content": "A1"},
        {"role": "assistant", "content": "Q2"},
        {"role": "user", "content": "A2"},
    ]
    result = await agent.run(_msg(conversation, "Final answer"))
    profile = result.output["profile"]
    assert "competency_nodes" in profile
    nodes = profile["competency_nodes"]
    assert len(nodes) > 0
    for node_name, scores in nodes.items():
        assert 0.0 <= scores["score"] <= 1.0
        assert 0.0 <= scores["confidence"] <= 1.0


@pytest.mark.asyncio
async def test_data_science_domain_profile() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Q1"}, {"role": "user", "content": "A1"},
        {"role": "assistant", "content": "Q2"}, {"role": "user", "content": "A2"},
    ]
    result = await agent.run(_msg(conversation, "Done", domain="data_science"))
    profile = result.output["profile"]
    assert profile["goals"][0]["domain"] == "data_science"
    assert "Python for Data Science" in profile["competency_nodes"]


@pytest.mark.asyncio
async def test_product_management_domain_profile() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Q1"}, {"role": "user", "content": "A1"},
        {"role": "assistant", "content": "Q2"}, {"role": "user", "content": "A2"},
    ]
    result = await agent.run(_msg(conversation, "Done", domain="product_management"))
    profile = result.output["profile"]
    assert "Agile and Scrum Basics" in profile["competency_nodes"]


@pytest.mark.asyncio
async def test_profile_includes_goals_and_availability() -> None:
    agent = IntakeAgent()
    conversation = [
        {"role": "assistant", "content": "Q1"}, {"role": "user", "content": "A1"},
        {"role": "assistant", "content": "Q2"}, {"role": "user", "content": "A2"},
    ]
    result = await agent.run(_msg(conversation, "Done"))
    profile = result.output["profile"]
    assert "goals" in profile
    assert "weekly_availability_hours" in profile
    assert profile["weekly_availability_hours"] > 0
    assert "preferred_formats" in profile
