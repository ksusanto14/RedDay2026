"""
Content Agent (US-027, US-028) — on-demand lesson generation.

Generates lesson content in three formats:
  - explain: conceptual explanation with analogies
  - example: worked example with step-by-step solution
  - exercise: coding problem with hints and solution (Sprint 8)

Adapts tone and vocabulary to the learner's background.
Caches output by SHA256(unit_id + profile_hash).
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from packages.agents.base import AgentTaskMessage, BaseAgent
from packages.shared.logging import get_logger
from packages.shared.security import sha256_hex

log = get_logger(__name__)

EXPLAIN_SYSTEM_PROMPT = """You are a world-class tutor generating a lesson explanation.

## Output format (Markdown):
1. **Overview** — 2-3 sentence summary
2. **Key Concepts** — each concept as a subsection with clear explanation
3. **Analogies** — relate to the learner's background: {learner_background}
4. **Common Misconceptions** — 2-3 pitfalls to avoid
5. **Summary** — bullet-point recap

Adapt vocabulary complexity to the learner's level.
Topic: {topic}
Difficulty: {difficulty}/5"""

EXAMPLE_SYSTEM_PROMPT = """You are a world-class tutor generating a worked example.

## Output format (Markdown):
1. **Problem Statement** — real-world scenario relevant to {learner_goal}
2. **Step-by-Step Solution** — numbered steps, each with explanation
3. **Code** (if applicable) — syntax-highlighted, commented
4. **Key Takeaways** — 3-5 bullet points

Topic: {topic}
Difficulty: {difficulty}/5"""

QUIZ_TEMPLATE = {
    "questions": [
        {
            "id": "",
            "prompt": "",
            "type": "multiple_choice",
            "options": [],
            "correct_answer": "",
            "explanation": "",
        }
    ]
}


class ContentAgent(BaseAgent[dict[str, Any]]):
    """
    Generates lesson content for a curriculum unit.

    Mock mode returns deterministic content for testing.
    Live mode calls the Anthropic API.
    """

    @property
    def name(self) -> str:
        return "content"

    async def execute(
        self, payload: dict[str, Any], context: AgentTaskMessage
    ) -> dict[str, Any]:
        """
        Payload:
          - unit_id: str
          - unit_title: str
          - difficulty: int (1-5)
          - format: "explain" | "example" | "exercise"
          - learner_background: str (summary of learner's experience)
          - learner_goal: str
          - profile_hash: str (for cache key)
          - mode: "live" | "mock"

        Returns:
          - content_id: UUID
          - body: Markdown lesson content
          - quiz: Quiz object (for explain/example formats)
          - cache_key: SHA256 for dedup
          - format: the format that was generated
        """
        unit_id = payload.get("unit_id", str(uuid.uuid4()))
        unit_title = payload.get("unit_title", "Unknown Topic")
        difficulty = payload.get("difficulty", 3)
        fmt = payload.get("format", "explain")
        learner_bg = payload.get("learner_background", "general learner")
        learner_goal = payload.get("learner_goal", "professional development")
        profile_hash = payload.get("profile_hash", "default")
        mode = payload.get("mode", "mock")

        cache_key = sha256_hex(f"{unit_id}:{profile_hash}:{fmt}")

        if mode == "live":
            body = await self._generate_live(unit_title, difficulty, fmt, learner_bg, learner_goal)
        else:
            body = self._generate_mock(unit_title, difficulty, fmt, learner_bg)

        quiz = self._generate_quiz(unit_title, difficulty) if fmt in ("explain", "example") else None

        content_id = str(uuid.uuid4())
        log.info(
            "content_generated",
            content_id=content_id,
            unit_title=unit_title,
            format=fmt,
            cache_key=cache_key[:16],
            body_length=len(body),
        )

        return {
            "content_id": content_id,
            "body": body,
            "quiz": quiz,
            "cache_key": cache_key,
            "format": fmt,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    async def _generate_live(
        self, title: str, difficulty: int, fmt: str, bg: str, goal: str
    ) -> str:
        """Call Anthropic API for real content generation."""
        try:
            from anthropic import AsyncAnthropic
            from apps.api.config import get_settings

            settings = get_settings()
            client = AsyncAnthropic(api_key=settings.anthropic_api_key)

            if fmt == "explain":
                prompt = EXPLAIN_SYSTEM_PROMPT.format(
                    topic=title, difficulty=difficulty, learner_background=bg
                )
            else:
                prompt = EXAMPLE_SYSTEM_PROMPT.format(
                    topic=title, difficulty=difficulty, learner_goal=goal
                )

            response = await client.messages.create(
                model=settings.anthropic_model,
                max_tokens=settings.anthropic_max_tokens,
                messages=[{"role": "user", "content": f"Generate a {fmt} lesson for: {title}"}],
                system=prompt,
            )
            return response.content[0].text

        except Exception as exc:
            log.warning("content_live_fallback", error=str(exc))
            return self._generate_mock(title, difficulty, fmt, bg)

    def _generate_mock(self, title: str, difficulty: int, fmt: str, bg: str) -> str:
        """Deterministic mock content for testing."""
        if fmt == "explain":
            return f"""# {title}

## Overview

{title} is a fundamental concept that every learner should understand.
This lesson covers the core principles and how they apply in practice.

## Key Concepts

### What is {title}?

{title} refers to the foundational principles and techniques used in this area.
Understanding this topic is essential for building more advanced skills.

### Why it matters

Mastering {title} enables you to:
- Build on more complex topics with confidence
- Apply these concepts in real-world projects
- Communicate effectively with peers about this domain

### Core principles

The key ideas behind {title} include:
1. **Foundation** — establishing the base knowledge
2. **Application** — putting theory into practice
3. **Integration** — connecting with related concepts

## Common Misconceptions

1. **"You need to memorize everything"** — Understanding principles matters more than memorization
2. **"This topic is too basic to spend time on"** — Strong fundamentals accelerate advanced learning
3. **"Theory and practice are separate"** — The best learning combines both

## Summary

- {title} is a core building block (difficulty {difficulty}/5)
- Focus on understanding principles, not memorizing facts
- Practice with real examples to solidify understanding
"""
        else:  # example
            return f"""# Worked Example: {title}

## Problem Statement

You're working on a project that requires applying {title} concepts.
Your task is to implement a solution that demonstrates understanding of the key principles.

## Step-by-Step Solution

### Step 1: Understand the requirements

Before writing any code, analyze what {title} requires:
- Identify the input and expected output
- Consider edge cases

### Step 2: Plan the approach

Break the problem into smaller parts:
1. Define the data structures needed
2. Outline the algorithm
3. Consider time and space complexity

### Step 3: Implement

```python
# Example implementation for {title}
def solve_{title.lower().replace(' ', '_')[:20]}(data):
    \"\"\"Apply {title} concepts to solve the problem.\"\"\"
    result = []
    for item in data:
        # Process each item using {title} principles
        processed = item  # placeholder logic
        result.append(processed)
    return result

# Test
sample = [1, 2, 3, 4, 5]
print(solve_{title.lower().replace(' ', '_')[:20]}(sample))
```

### Step 4: Verify

Test your solution with multiple inputs to confirm correctness.

## Key Takeaways

- Always start by understanding the problem before coding
- Break complex problems into smaller, manageable steps
- Test with edge cases, not just happy paths
- {title} concepts can be applied across many domains
- Difficulty level: {difficulty}/5
"""

    def _generate_quiz(self, title: str, difficulty: int) -> dict[str, Any]:
        """Generate a multiple-choice quiz for the lesson."""
        return {
            "questions": [
                {
                    "id": str(uuid.uuid4()),
                    "prompt": f"What is the primary purpose of {title}?",
                    "type": "multiple_choice",
                    "options": [
                        f"To provide foundational knowledge in {title}",
                        "To replace all other learning methods",
                        "To memorize facts without understanding",
                        "None of the above",
                    ],
                    "correct_answer": f"To provide foundational knowledge in {title}",
                    "explanation": f"{title} provides essential building blocks for more advanced topics.",
                },
                {
                    "id": str(uuid.uuid4()),
                    "prompt": f"Which approach is most effective for learning {title}?",
                    "type": "multiple_choice",
                    "options": [
                        "Memorizing definitions only",
                        "Combining theory with practice",
                        "Skipping fundamentals for advanced topics",
                        "Reading without applying",
                    ],
                    "correct_answer": "Combining theory with practice",
                    "explanation": "The most effective learning combines understanding principles with hands-on practice.",
                },
                {
                    "id": str(uuid.uuid4()),
                    "prompt": f"At difficulty level {difficulty}/5, what should a learner focus on?",
                    "type": "multiple_choice",
                    "options": [
                        "Only the most advanced aspects",
                        "Building a strong foundation before advancing",
                        "Skipping to the next topic immediately",
                        "Avoiding practice exercises",
                    ],
                    "correct_answer": "Building a strong foundation before advancing",
                    "explanation": "A solid foundation at each level ensures sustainable progress.",
                },
            ]
        }
