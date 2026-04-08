"""
Tests for Assessor Agent — LLM-as-judge (US-035).

Covers:
  - Empty response gets score 0
  - Short response gets low score
  - Long detailed response gets high score
  - Keyword matches boost accuracy
  - Rubric breakdown has all 4 criteria
  - Mastery threshold determines pass/fail
  - Feedback is specific and ≥2 sentences
"""
import pytest
from packages.agents.base import AgentTaskMessage
from packages.agents.assessor import AssessorAgent


def _msg(response: str = "", topic: str = "Linear Regression",
         expected: list[str] | None = None, threshold: float = 0.7) -> AgentTaskMessage:
    return AgentTaskMessage(
        session_id="test", agent_name="assessor", task_type="grade",
        payload={
            "learner_response": response,
            "topic": topic,
            "expected_concepts": expected or ["slope", "intercept", "least squares", "prediction"],
            "mastery_threshold": threshold,
            "mode": "mock",
        },
    )


@pytest.mark.asyncio
async def test_empty_response_scores_zero() -> None:
    agent = AssessorAgent()
    result = await agent.run(_msg(""))
    assert result.output["score"] == 0.0
    assert result.output["passed"] is False


@pytest.mark.asyncio
async def test_short_response_low_score() -> None:
    agent = AssessorAgent()
    result = await agent.run(_msg("Linear regression is a method."))
    assert result.output["score"] < 0.5


@pytest.mark.asyncio
async def test_detailed_response_high_score() -> None:
    agent = AssessorAgent()
    response = (
        "Linear regression is a method that finds the best-fitting line through data points. "
        "It works by minimizing the sum of squared differences between predicted and actual values, "
        "known as least squares. The line is defined by a slope and intercept. "
        "Because the relationship is linear, we can use it for prediction of continuous values. "
        "For example, predicting house prices based on square footage. "
        "Therefore, linear regression is fundamental to understanding more complex models."
    )
    result = await agent.run(_msg(response))
    assert result.output["score"] >= 0.6
    assert result.output["passed"] is True


@pytest.mark.asyncio
async def test_keyword_matches_boost_accuracy() -> None:
    agent = AssessorAgent()
    # Response with all expected keywords
    r1 = await agent.run(_msg(
        "The slope and intercept define the line. Least squares minimizes error. Used for prediction."
    ))
    # Response without keywords
    r2 = await agent.run(_msg(
        "This is a statistical method that works with data points and numbers."
    ))
    assert r1.output["score"] > r2.output["score"]


@pytest.mark.asyncio
async def test_rubric_has_four_criteria() -> None:
    agent = AssessorAgent()
    result = await agent.run(_msg("Some answer about linear regression."))
    breakdown = result.output["rubric_breakdown"]
    assert "accuracy" in breakdown
    assert "completeness" in breakdown
    assert "understanding" in breakdown
    assert "clarity" in breakdown
    for criterion in breakdown.values():
        assert "score" in criterion
        assert 0.0 <= criterion["score"] <= 1.0


@pytest.mark.asyncio
async def test_threshold_determines_pass_fail() -> None:
    agent = AssessorAgent()
    response = "Linear regression uses slope and intercept for prediction. Because it's simple."
    # Low threshold → pass
    r1 = await agent.run(_msg(response, threshold=0.3))
    assert r1.output["passed"] is True
    # High threshold → fail
    r2 = await agent.run(_msg(response, threshold=0.95))
    assert r2.output["passed"] is False


@pytest.mark.asyncio
async def test_feedback_is_nonempty() -> None:
    agent = AssessorAgent()
    result = await agent.run(_msg("Linear regression is useful because it predicts values."))
    feedback = result.output["feedback"]
    assert len(feedback) > 20


@pytest.mark.asyncio
async def test_different_topics_work() -> None:
    agent = AssessorAgent()
    result = await agent.run(_msg(
        "Object-oriented programming uses classes and inheritance to organize code.",
        topic="Object-Oriented Programming",
        expected=["classes", "inheritance", "encapsulation", "polymorphism"],
    ))
    assert result.output["score"] > 0
    assert "rubric_breakdown" in result.output
