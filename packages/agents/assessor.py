"""
Assessor Agent (US-035) — LLM-as-judge for short-answer and open-ended grading.

Uses a structured rubric with chain-of-thought reasoning to produce:
  - score (0.0–1.0)
  - passed (bool, based on mastery threshold)
  - feedback (specific, actionable, ≥2 sentences)
  - rubric_breakdown (per-criterion scores)

Mock mode returns deterministic scores based on answer length/keywords.
Live mode calls the Anthropic API with a judge prompt.
"""
from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.shared.logging import get_logger

log = get_logger(__name__)

JUDGE_SYSTEM_PROMPT = """You are an expert assessor grading a learner's response.

## Topic: {topic}
## Expected concepts: {expected_concepts}

## Rubric (score each 0.0–1.0):
1. **Accuracy** — Are the facts and concepts correct?
2. **Completeness** — Does the answer address all key aspects?
3. **Understanding** — Does the learner demonstrate genuine understanding vs. rote repetition?
4. **Clarity** — Is the answer well-organized and clearly expressed?

## Your task:
1. Think step-by-step about the learner's response
2. Score each rubric criterion 0.0–1.0
3. Calculate the overall score as the weighted average (accuracy 35%, completeness 25%, understanding 25%, clarity 15%)
4. Provide specific feedback (≥2 sentences) that is encouraging but honest

## Output JSON:
```json
{{
  "rubric_breakdown": {{
    "accuracy": {{"score": 0.0, "reasoning": "..."}},
    "completeness": {{"score": 0.0, "reasoning": "..."}},
    "understanding": {{"score": 0.0, "reasoning": "..."}},
    "clarity": {{"score": 0.0, "reasoning": "..."}}
  }},
  "overall_score": 0.0,
  "feedback": "..."
}}
```"""

RUBRIC_WEIGHTS = {
    "accuracy": 0.35,
    "completeness": 0.25,
    "understanding": 0.25,
    "clarity": 0.15,
}


class AssessorAgent(BaseAgent[dict[str, Any]]):
    """Evaluates learner responses using LLM-as-judge or mock heuristics."""

    @property
    def name(self) -> str:
        return "assessor"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Payload:
          - learner_response: str (the answer text)
          - topic: str (unit title)
          - expected_concepts: list[str] (key terms that should appear)
          - mastery_threshold: float (default 0.7)
          - mode: "live" | "mock"

        Returns:
          - score: float 0.0–1.0
          - passed: bool
          - feedback: str
          - rubric_breakdown: dict
        """
        response_text = payload.get("learner_response", "")
        topic = payload.get("topic", "Unknown Topic")
        expected = payload.get("expected_concepts", [])
        threshold = payload.get("mastery_threshold", 0.7)
        mode = payload.get("mode", "mock")

        if mode == "live":
            result = await self._judge_live(response_text, topic, expected)
        else:
            result = self._judge_mock(response_text, topic, expected)

        score = result["overall_score"]
        passed = score >= threshold

        if passed:
            if score >= 0.9:
                prefix = "Excellent work! "
            else:
                prefix = "Good job! "
        else:
            prefix = "Keep going — "

        feedback = prefix + result["feedback"]

        return {
            "score": round(score, 3),
            "passed": passed,
            "feedback": feedback,
            "rubric_breakdown": result["rubric_breakdown"],
            "mastery_threshold": threshold,
        }

    async def _judge_live(
        self, response: str, topic: str, expected: list[str]
    ) -> dict[str, Any]:
        """Use Anthropic API as LLM-as-judge."""
        try:
            from anthropic import AsyncAnthropic
            from apps.api.config import get_settings

            settings = get_settings()
            client = AsyncAnthropic(api_key=settings.anthropic_api_key)

            system = JUDGE_SYSTEM_PROMPT.format(
                topic=topic,
                expected_concepts=", ".join(expected) if expected else "general understanding",
            )

            msg = await client.messages.create(
                model=settings.anthropic_model,
                max_tokens=1024,
                system=system,
                messages=[{"role": "user", "content": f"Learner's response:\n\n{response}"}],
            )

            text = msg.content[0].text
            return self._parse_judge_response(text)

        except Exception as exc:
            log.warning("assessor_live_fallback", error=str(exc))
            return self._judge_mock(response, topic, expected)

    def _judge_mock(
        self, response: str, topic: str, expected: list[str]
    ) -> dict[str, Any]:
        """
        Deterministic mock grading based on heuristics:
          - Length contributes to completeness
          - Keyword matches contribute to accuracy
          - Sentence count contributes to clarity
        """
        if not response.strip():
            return {
                "overall_score": 0.0,
                "feedback": "No response provided. Try explaining the concept in your own words.",
                "rubric_breakdown": {k: {"score": 0.0, "reasoning": "No response"} for k in RUBRIC_WEIGHTS},
            }

        words = response.lower().split()
        word_count = len(words)
        sentences = [s.strip() for s in re.split(r'[.!?]', response) if s.strip()]

        # Accuracy: keyword matching
        if expected:
            matches = sum(1 for kw in expected if kw.lower() in response.lower())
            accuracy = min(1.0, matches / len(expected))
        else:
            accuracy = 0.6 if word_count > 20 else 0.3

        # Completeness: based on response length
        if word_count >= 100:
            completeness = 0.9
        elif word_count >= 50:
            completeness = 0.7
        elif word_count >= 20:
            completeness = 0.5
        else:
            completeness = 0.2

        # Understanding: has the topic name and uses explanation-like language
        explanation_words = {"because", "therefore", "means", "example", "works", "allows", "helps"}
        explanation_count = sum(1 for w in words if w in explanation_words)
        understanding = min(1.0, 0.3 + explanation_count * 0.15)
        if topic.lower().split()[0] in response.lower():
            understanding = min(1.0, understanding + 0.2)

        # Clarity: based on sentence structure
        if len(sentences) >= 3:
            clarity = 0.8
        elif len(sentences) >= 2:
            clarity = 0.6
        else:
            clarity = 0.3

        overall = (
            accuracy * RUBRIC_WEIGHTS["accuracy"]
            + completeness * RUBRIC_WEIGHTS["completeness"]
            + understanding * RUBRIC_WEIGHTS["understanding"]
            + clarity * RUBRIC_WEIGHTS["clarity"]
        )

        breakdown = {
            "accuracy": {"score": round(accuracy, 2), "reasoning": f"Matched {int(accuracy*100)}% of expected concepts"},
            "completeness": {"score": round(completeness, 2), "reasoning": f"Response is {word_count} words"},
            "understanding": {"score": round(understanding, 2), "reasoning": f"Contains {explanation_count} explanation indicators"},
            "clarity": {"score": round(clarity, 2), "reasoning": f"Has {len(sentences)} distinct sentences"},
        }

        if overall >= 0.7:
            feedback = f"Your explanation of {topic} demonstrates solid understanding of the key concepts."
        elif overall >= 0.4:
            feedback = f"You're on the right track with {topic}. Try to include more specific details and examples."
        else:
            feedback = f"Review the material on {topic} and try to explain the core concepts in your own words."

        return {
            "overall_score": round(overall, 3),
            "feedback": feedback,
            "rubric_breakdown": breakdown,
        }

    def _parse_judge_response(self, text: str) -> dict[str, Any]:
        """Extract JSON from the LLM judge response."""
        try:
            if "```json" in text:
                start = text.index("```json") + 7
                end = text.index("```", start)
                return json.loads(text[start:end].strip())
            if "{" in text:
                start = text.index("{")
                depth = 0
                for i, c in enumerate(text[start:], start):
                    if c == "{": depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            return json.loads(text[start:i + 1])
        except (json.JSONDecodeError, ValueError):
            pass

        return {
            "overall_score": 0.5,
            "feedback": "Could not parse assessment. Please try again.",
            "rubric_breakdown": {},
        }
