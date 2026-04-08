"""
Intake Agent (US-018) — Learner onboarding and competency elicitation.

Conducts a conversational diagnostic interview to:
  1. Elicit learner goals and constraints
  2. Probe prior knowledge at multiple depth levels
  3. Produce a scored CompetencyModel with confidence values

Uses chain-of-thought prompting with explicit uncertainty quantification.
Each competency claim includes a confidence score.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.agents.prompt_guard import wrap_user_input
from packages.shared.logging import get_logger

log = get_logger(__name__)

# ── System prompt for the Intake Agent ────────────────────────────────────────

INTAKE_SYSTEM_PROMPT = """You are the Intake Agent for ACE (Adaptive Curriculum Engine).
Your job is to conduct a diagnostic interview with a new learner to build their competency profile.

## Your goals:
1. Understand the learner's target learning goal and domain
2. Assess their current knowledge level across relevant topics
3. Identify specific competency gaps
4. Determine their available time and preferred learning format

## Interview structure:
- Ask 5-8 focused questions (not more than 10)
- Start broad, then drill into areas of uncertainty
- Ask ONE question at a time
- Be encouraging and conversational, not interrogative

## When you have enough information, output a JSON competency assessment:
```json
{
  "goals": [{"domain": "...", "target_role": "..."}],
  "weekly_availability_hours": <number>,
  "preferred_formats": ["text", "exercise", "example"],
  "competency_nodes": {
    "<topic_name>": {"score": <0.0-1.0>, "confidence": <0.0-1.0>, "evidence": "<brief reason>"}
  },
  "interview_complete": true,
  "summary": "<one paragraph summary of the learner's profile>"
}
```

## Scoring guide:
- score 0.0-0.2: No knowledge
- score 0.2-0.4: Heard of it, can't explain
- score 0.4-0.6: Can explain basics
- score 0.6-0.8: Can apply in practice
- score 0.8-1.0: Expert level

- confidence 0.0-0.3: Guessing based on limited evidence
- confidence 0.3-0.6: Moderate evidence from conversation
- confidence 0.6-1.0: Strong evidence from specific answers

Think step by step about each assessment. Be honest about your uncertainty."""


# ── Intake Agent implementation ───────────────────────────────────────────────

class IntakeAgent(BaseAgent[dict[str, Any]]):
    """
    Conducts the onboarding interview.

    In production: calls the Anthropic API with conversation history.
    In test/offline mode: returns a deterministic mock profile.
    """

    @property
    def name(self) -> str:
        return "intake"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Process an interview turn.

        Payload:
          - conversation_history: list of {"role": "user"|"assistant", "content": "..."}
          - user_message: latest user input (already screened by prompt guard)
          - domain: target domain (e.g. "data_science")
          - mode: "live" | "mock" (for testing without API key)

        Returns:
          - response: agent's next message to the learner
          - profile: LearnerProfile dict (null until interview complete)
          - interview_complete: bool
        """
        mode = payload.get("mode", "mock")
        conversation = payload.get("conversation_history", [])
        user_message = payload.get("user_message", "")
        domain = payload.get("domain", "software_engineering")

        if mode == "live":
            return await self._live_interview(conversation, user_message, domain)
        else:
            return await self._mock_interview(conversation, user_message, domain)

    async def _live_interview(
        self,
        conversation: list[dict[str, str]],
        user_message: str,
        domain: str,
    ) -> dict[str, Any]:
        """Call the Anthropic API for a real interview turn."""
        try:
            from anthropic import AsyncAnthropic
            from apps.api.config import get_settings

            settings = get_settings()
            client = AsyncAnthropic(api_key=settings.anthropic_api_key)

            messages = list(conversation)
            if user_message:
                messages.append({"role": "user", "content": user_message})

            response = await client.messages.create(
                model=settings.anthropic_model,
                max_tokens=settings.anthropic_max_tokens,
                system=INTAKE_SYSTEM_PROMPT,
                messages=messages,
            )

            assistant_text = response.content[0].text
            tokens_used = (response.usage.input_tokens + response.usage.output_tokens)

            # Check if the response contains a completed profile
            profile = self._extract_profile(assistant_text)

            return {
                "response": assistant_text,
                "profile": profile,
                "interview_complete": profile is not None,
                "tokens_used": tokens_used,
                "model_id": settings.anthropic_model,
            }

        except ImportError:
            log.warning("anthropic_not_available", fallback="mock")
            return await self._mock_interview(conversation, user_message, domain)
        except Exception as exc:
            log.error("intake_api_error", error=str(exc))
            raise

    async def _mock_interview(
        self,
        conversation: list[dict[str, str]],
        user_message: str,
        domain: str,
    ) -> dict[str, Any]:
        """
        Deterministic mock for testing.
        Simulates a 3-turn interview then produces a profile.
        """
        turn = len(conversation) // 2  # each turn = user + assistant

        if turn == 0:
            return {
                "response": (
                    f"Welcome! I'll help assess your current knowledge in {domain}. "
                    "To start, can you tell me about your background? "
                    "What's your current role, and what experience do you have with this subject?"
                ),
                "profile": None,
                "interview_complete": False,
            }

        if turn == 1:
            return {
                "response": (
                    "Great, that helps me understand where you're starting from. "
                    "Let me ask a few specific questions to gauge your level. "
                    "Can you explain what a function is and when you'd use one? "
                    "How comfortable are you with data structures like arrays and dictionaries?"
                ),
                "profile": None,
                "interview_complete": False,
            }

        # Turn 2+: complete the interview with a mock profile
        profile = self._build_mock_profile(domain, user_message)
        return {
            "response": (
                "Thank you for those detailed answers! I now have a good picture "
                "of your current skills. I've created your learning profile and "
                "we're ready to build your personalized curriculum."
            ),
            "profile": profile,
            "interview_complete": True,
        }

    def _build_mock_profile(self, domain: str, user_input: str) -> dict[str, Any]:
        """Build a representative mock profile for testing."""
        if domain == "data_science":
            nodes = {
                "Basic Statistics (Mean, Median, Mode)": {"score": 0.7, "confidence": 0.6, "evidence": "user described statistical background"},
                "Probability Fundamentals": {"score": 0.5, "confidence": 0.5, "evidence": "some familiarity mentioned"},
                "Linear Algebra Basics (Vectors, Matrices)": {"score": 0.3, "confidence": 0.4, "evidence": "limited experience"},
                "Python for Data Science": {"score": 0.8, "confidence": 0.7, "evidence": "active Python user"},
                "Pandas DataFrames": {"score": 0.6, "confidence": 0.6, "evidence": "used in projects"},
                "Linear Regression": {"score": 0.2, "confidence": 0.3, "evidence": "heard of it"},
                "Neural Network Fundamentals": {"score": 0.1, "confidence": 0.5, "evidence": "no experience stated"},
            }
        elif domain == "product_management":
            nodes = {
                "What is Product Management": {"score": 0.6, "confidence": 0.7, "evidence": "general awareness"},
                "User Research Methods": {"score": 0.3, "confidence": 0.4, "evidence": "limited exposure"},
                "Agile and Scrum Basics": {"score": 0.7, "confidence": 0.6, "evidence": "used at work"},
                "Product Metrics (North Star, KPIs)": {"score": 0.2, "confidence": 0.3, "evidence": "new to metrics"},
                "Prioritization Frameworks (RICE, MoSCoW)": {"score": 0.1, "confidence": 0.4, "evidence": "not familiar"},
            }
        else:  # software_engineering
            nodes = {
                "Variables and Data Types": {"score": 0.9, "confidence": 0.8, "evidence": "strong fundamentals"},
                "Control Flow (if/else/loops)": {"score": 0.9, "confidence": 0.8, "evidence": "strong fundamentals"},
                "Functions and Scope": {"score": 0.8, "confidence": 0.7, "evidence": "actively uses functions"},
                "Arrays and Strings": {"score": 0.7, "confidence": 0.6, "evidence": "comfortable"},
                "Object-Oriented Programming": {"score": 0.5, "confidence": 0.5, "evidence": "some usage"},
                "SQL and Relational Databases": {"score": 0.3, "confidence": 0.4, "evidence": "basic queries only"},
                "HTTP and REST APIs": {"score": 0.4, "confidence": 0.5, "evidence": "consumer, not builder"},
                "Unit Testing": {"score": 0.2, "confidence": 0.3, "evidence": "minimal experience"},
                "Design Patterns (Creational)": {"score": 0.1, "confidence": 0.4, "evidence": "not familiar"},
            }

        return {
            "goals": [{"domain": domain, "target_role": f"{domain.replace('_', ' ').title()} Professional"}],
            "weekly_availability_hours": 10,
            "preferred_formats": ["text", "exercise", "example"],
            "competency_nodes": nodes,
            "interview_complete": True,
            "summary": f"Learner with mixed experience in {domain}. Strong in some foundational areas, gaps in advanced topics.",
        }

    def _extract_profile(self, text: str) -> dict[str, Any] | None:
        """Try to extract a JSON profile block from the agent's response."""
        try:
            # Look for JSON block in markdown code fence
            if "```json" in text:
                start = text.index("```json") + 7
                end = text.index("```", start)
                json_str = text[start:end].strip()
            elif "```" in text:
                start = text.index("```") + 3
                end = text.index("```", start)
                json_str = text[start:end].strip()
            elif "{" in text:
                # Try to find the outermost JSON object
                start = text.index("{")
                depth = 0
                end = start
                for i, c in enumerate(text[start:], start):
                    if c == "{":
                        depth += 1
                    elif c == "}":
                        depth -= 1
                        if depth == 0:
                            end = i + 1
                            break
                json_str = text[start:end]
            else:
                return None

            profile = json.loads(json_str)
            if profile.get("interview_complete"):
                return profile
            return None
        except (json.JSONDecodeError, ValueError):
            return None
