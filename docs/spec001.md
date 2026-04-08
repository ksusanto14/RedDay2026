# Software Engineering Specification
## Adaptive Curriculum Engine (ACE) — Multi-Agent Orchestration Platform

**Version:** 1.0.0
**Status:** Draft
**Date:** 2026-04-08
**Author:** RedDay2026 Team

---

## Table of Contents

1. [Problem Statement](#1-problem-statement)
2. [Goals and Non-Goals](#2-goals-and-non-goals)
3. [User Personas](#3-user-personas)
4. [Functional Requirements](#4-functional-requirements)
5. [Non-Functional Requirements](#5-non-functional-requirements)
6. [System Architecture](#6-system-architecture)
7. [Agent Design](#7-agent-design)
8. [Data Models](#8-data-models)
9. [API Contracts](#9-api-contracts)
10. [Tech Stack](#10-tech-stack)
11. [Security](#11-security)
12. [Testing Strategy](#12-testing-strategy)
13. [Deployment & Infrastructure](#13-deployment--infrastructure)
14. [Milestones](#14-milestones)
15. [Open Questions](#15-open-questions)

---

## 1. Problem Statement

Generic online courses fail most learners. A one-size-fits-all curriculum ignores prior knowledge, preferred learning styles, available time, and career goals. The result is high dropout rates, wasted time on material already known, and frustration when prerequisite gaps are hit mid-course.

**ACE** solves this by deploying a network of specialized AI agents that collaboratively assess a learner's profile, design a personalized curriculum path, generate lesson content on demand, validate comprehension, and adapt in real time based on performance signals.

---

## 2. Goals and Non-Goals

### Goals

| # | Goal |
|---|------|
| G1 | Generate a fully personalized curriculum within 60 seconds of a learner's onboarding interview. |
| G2 | Continuously adapt lesson difficulty, pacing, and format based on real-time performance data. |
| G3 | Support any subject domain without domain-specific hardcoding. |
| G4 | Provide transparent explanations of why a curriculum was structured as it was. |
| G5 | Allow human instructors to review, override, or augment agent-generated content. |
| G6 | Enable multi-modal content output: text, quizzes, code exercises, video scripts, diagrams. |

### Non-Goals

- ACE is **not** a video hosting platform. It produces video scripts; delivery is out of scope.
- ACE does **not** issue accredited certifications in v1.
- ACE does **not** replace human instructors; it augments them.
- Real-time collaborative sessions (live tutoring) are out of scope for v1.

---

## 3. User Personas

### 3.1 The Self-Directed Learner (Primary)
- **Who:** Professional seeking to upskill (e.g., software engineer learning ML, marketer learning data analytics).
- **Need:** A structured path from current knowledge to target skill, respecting their busy schedule.
- **Pain point:** Existing courses either assume too much or too little background.

### 3.2 The Instructor / Course Author
- **Who:** Educator or SME who wants to build personalized courses at scale without writing every variant manually.
- **Need:** A tool that takes their raw syllabus and generates adaptive versions for each enrolled learner.
- **Pain point:** Authoring individual learning paths is prohibitively time-consuming.

### 3.3 The Enterprise L&D Administrator
- **Who:** Corporate learning & development manager deploying training programs.
- **Need:** Bulk enrollment, compliance tracking, reporting on learner outcomes.
- **Pain point:** Off-the-shelf LMS content is static and generic.

---

## 4. Functional Requirements

### 4.1 Onboarding & Assessment

| ID | Requirement |
|----|-------------|
| F-OB-01 | The system shall conduct a conversational intake interview to establish the learner's current knowledge level, goals, time availability, and preferred learning modalities. |
| F-OB-02 | The system shall infer competency gaps by asking targeted diagnostic questions and analyzing responses. |
| F-OB-03 | The system shall present a draft curriculum to the learner for review before finalizing. |
| F-OB-04 | Learners shall be able to modify goals, constraints, or preferences post-onboarding and trigger re-planning. |

### 4.2 Curriculum Generation

| ID | Requirement |
|----|-------------|
| F-CG-01 | The system shall decompose a learning goal into a dependency-ordered graph of learning units (topics). |
| F-CG-02 | The system shall assign estimated time, difficulty level, and prerequisite tags to each unit. |
| F-CG-03 | The system shall generate at least three lesson formats per unit: conceptual explanation, worked example, and practice exercise. |
| F-CG-04 | The system shall produce a weekly schedule aligned to the learner's stated availability. |

### 4.3 Lesson Delivery

| ID | Requirement |
|----|-------------|
| F-LD-01 | Lessons shall be delivered as structured Markdown documents with embedded quizzes and code blocks. |
| F-LD-02 | The system shall provide an interactive Q&A mode per lesson, answered in context of the current unit. |
| F-LD-03 | Code exercises shall include test cases and a sandboxed execution environment. |
| F-LD-04 | The system shall generate hint sequences (3 progressive hints) before revealing a full solution. |

### 4.4 Adaptive Loop

| ID | Requirement |
|----|-------------|
| F-AL-01 | The system shall analyze quiz and exercise performance after each lesson and update the learner's competency model. |
| F-AL-02 | If a learner scores below the mastery threshold (configurable, default 70%) on a unit, the system shall generate a remediation lesson. |
| F-AL-03 | If a learner scores above the mastery threshold on a diagnostic (pre-assessment), the system shall skip that unit. |
| F-AL-04 | The system shall detect stale sessions (no activity > N days, configurable) and send a re-engagement summary. |

### 4.5 Instructor Controls

| ID | Requirement |
|----|-------------|
| F-IC-01 | Instructors shall be able to upload a syllabus (PDF, DOCX, Markdown) as a curriculum seed. |
| F-IC-02 | Instructors shall be able to lock specific units (prevent agent modification). |
| F-IC-03 | Instructors shall receive a review queue of agent-generated content with approve/reject/edit actions. |
| F-IC-04 | Instructors shall have access to cohort-level analytics: completion rates, mastery distribution, common failure points. |

### 4.6 Administration

| ID | Requirement |
|----|-------------|
| F-AD-01 | Admins shall be able to manage users, roles (learner, instructor, admin), and organization settings. |
| F-AD-02 | The system shall export learner progress data as CSV and JSON. |
| F-AD-03 | The system shall support SSO via SAML 2.0 and OAuth 2.0 (Google, Microsoft). |

---

## 5. Non-Functional Requirements

### 5.1 Performance

| ID | Requirement |
|----|-------------|
| NFR-P-01 | Curriculum generation (first draft) shall complete in ≤ 60 seconds for a single learner. |
| NFR-P-02 | Lesson content generation shall complete in ≤ 15 seconds per lesson unit. |
| NFR-P-03 | API endpoints shall return responses at P99 ≤ 2 seconds under normal load. |
| NFR-P-04 | The system shall support 1,000 concurrent active learner sessions without degradation. |

### 5.2 Reliability

| ID | Requirement |
|----|-------------|
| NFR-R-01 | The system shall target 99.9% monthly uptime (SLA). |
| NFR-R-02 | Agent failures shall be isolated; a single agent crash shall not terminate an active session. |
| NFR-R-03 | All learner progress data shall be persisted before each agent handoff (checkpoint pattern). |

### 5.3 Scalability

| ID | Requirement |
|----|-------------|
| NFR-S-01 | The architecture shall scale horizontally; no shared in-memory state between API server instances. |
| NFR-S-02 | Agent workers shall be independently scalable via a message queue. |

### 5.4 Security

| ID | Requirement |
|----|-------------|
| NFR-SEC-01 | All data in transit shall be encrypted with TLS 1.3+. |
| NFR-SEC-02 | All data at rest shall be encrypted (AES-256). |
| NFR-SEC-03 | PII shall be isolated in a dedicated data store with field-level encryption. |
| NFR-SEC-04 | Prompt injection attacks shall be mitigated via input sanitization and agent sandboxing. |

### 5.5 Observability

| ID | Requirement |
|----|-------------|
| NFR-O-01 | Every agent action shall emit a structured log event with trace ID, agent name, input hash, output hash, latency, and token usage. |
| NFR-O-02 | The system shall expose a real-time metrics dashboard (agent throughput, error rates, queue depths). |
| NFR-O-03 | Distributed tracing shall span the full orchestration call graph. |

---

## 6. System Architecture

### 6.1 High-Level Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         Client Layer                            │
│   Web App (React)   │   Mobile (React Native)   │   API Client  │
└──────────────────────────────┬──────────────────────────────────┘
                               │ HTTPS / WebSocket
┌──────────────────────────────▼──────────────────────────────────┐
│                          API Gateway                            │
│        Rate Limiting · Auth (JWT) · Request Routing             │
└───────────┬─────────────────────────────────────┬───────────────┘
            │ REST / GraphQL                       │ WebSocket
┌───────────▼───────────────┐         ┌────────────▼──────────────┐
│     Application Server    │         │   Real-Time Event Server  │
│  (Node.js / FastAPI)      │         │   (Socket.IO / Redis Pub) │
└───────────┬───────────────┘         └────────────┬──────────────┘
            │                                      │
┌───────────▼──────────────────────────────────────▼──────────────┐
│                      Orchestration Layer                         │
│                   Orchestrator Agent (primary)                   │
│   ┌──────────────────────────────────────────────────────────┐  │
│   │              Agent Message Bus (Redis Streams)           │  │
│   └───┬──────────┬──────────┬──────────┬──────────┬──────────┘  │
│       │          │          │          │          │             │
│   Intake      Planner   Content    Assessor   Adaptor          │
│   Agent       Agent      Agent      Agent      Agent           │
└───────────────────────────────────────────────────────────────┘
            │
┌───────────▼───────────────────────────────────────────────────┐
│                         Data Layer                             │
│  PostgreSQL (relational)  │  Redis (cache/queue)  │  S3 (blobs)│
│  Pinecone / pgvector      │  (semantic search)                 │
└───────────────────────────────────────────────────────────────┘
```

### 6.2 Orchestration Model

The system uses a **hierarchical multi-agent orchestration** pattern:

- The **Orchestrator Agent** is the entry point for every learner session. It owns the session state machine, delegates tasks to specialist agents via the message bus, and aggregates results.
- Specialist agents are **stateless workers**. They receive a task payload, execute against an LLM, and return a structured result. They do not call each other directly.
- Agent communication is **asynchronous** via Redis Streams with a synchronous facade exposed to the application server for request-response flows.
- Each agent interaction is persisted to a **task ledger** (PostgreSQL) before the next step begins, enabling crash recovery and audit.

### 6.3 Session State Machine

```
INITIAL ──► ONBOARDING ──► PLANNING ──► ACTIVE
                                          │
                              ┌───────────┼───────────┐
                          LESSON_IN   QUIZ_IN    REMEDIATION
                          PROGRESS    PROGRESS   IN_PROGRESS
                              └───────────┼───────────┘
                                          │
                                     UNIT_COMPLETE
                                          │
                                 ┌────────┴────────┐
                             MORE_UNITS         CURRICULUM
                             REMAINING           COMPLETE
```

---

## 7. Agent Design

### 7.1 Orchestrator Agent

**Responsibility:** Session lifecycle management, task delegation, state transitions.

**Inputs:** User message, session state, task ledger.

**Outputs:** Delegated task messages, updated session state, response to API server.

**Key behaviors:**
- Parses user intent and maps it to the current state machine node.
- Selects the appropriate specialist agent(s) for the required task.
- Handles specialist agent timeouts with retry (max 2) then graceful degradation.
- Maintains a running `ReasoningLog` visible to instructors and admins.

---

### 7.2 Intake Agent

**Responsibility:** Learner onboarding — goal elicitation, prior knowledge assessment, constraint collection.

**Inputs:** Conversation history, domain ontology.

**Outputs:** `LearnerProfile` object (see Data Models §8.2).

**Key behaviors:**
- Conducts a structured but conversational diagnostic interview (max 10 turns).
- Uses a domain knowledge graph to probe competency at the right depth.
- Produces confidence scores per competency node, not binary pass/fail.

**Prompt strategy:** Chain-of-thought with explicit uncertainty quantification. The agent must output both its assessment and its confidence level for each claim.

---

### 7.3 Planner Agent

**Responsibility:** Transforms a `LearnerProfile` into a `CurriculumPlan`.

**Inputs:** `LearnerProfile`, domain ontology, instructor-provided syllabus seed (optional).

**Outputs:** `CurriculumPlan` (ordered unit graph with metadata).

**Key behaviors:**
- Performs topological sort on the domain knowledge graph, filtered to gaps in the learner's profile.
- Assigns estimated duration and difficulty per unit.
- Generates a weekly schedule respecting stated time availability.
- Produces a plain-language rationale for every structural decision (for transparency, F-OB-04).

**Algorithm:** BFS over domain knowledge graph starting from known competency nodes, collecting unmastered nodes up to target depth, then topological sort for prerequisite ordering.

---

### 7.4 Content Agent

**Responsibility:** On-demand generation of lesson content for a specified unit.

**Inputs:** Unit metadata, `LearnerProfile`, content format specifier (`explain` | `example` | `exercise`).

**Outputs:** Structured lesson document (`LessonContent` object).

**Key behaviors:**
- Adapts tone, vocabulary complexity, and analogy selection to the learner's stated background.
- For `exercise` type: generates problem statement, test cases, hint sequence (3 levels), and model solution.
- Caches generated content by `(unit_id, profile_hash)` to avoid redundant LLM calls.
- Retrieves semantically similar past content via vector search before generating fresh content (RAG).

---

### 7.5 Assessor Agent

**Responsibility:** Evaluates learner responses to quizzes and exercises, updates the competency model.

**Inputs:** Learner response, expected answer / rubric, current `CompetencyModel`.

**Outputs:** `AssessmentResult` (score, feedback, updated `CompetencyModel`).

**Key behaviors:**
- For open-ended responses: uses LLM-as-judge with a structured rubric to produce a score and specific feedback.
- For code exercises: runs submitted code in a sandboxed container against test cases; LLM provides qualitative feedback on style and approach.
- Updates Bayesian competency estimates per knowledge node.

---

### 7.6 Adaptor Agent

**Responsibility:** Analyzes performance trends and recommends curriculum adjustments.

**Inputs:** `AssessmentHistory`, current `CurriculumPlan`, `LearnerProfile`.

**Outputs:** `CurriculumDiff` (units to add, remove, reorder, or regenerate).

**Key behaviors:**
- Fires after each unit completion.
- Detects struggle patterns (low scores, excessive hint usage, repeated attempts).
- Detects mastery signals (high scores, fast completion) and recommends skipping ahead.
- Generates a human-readable explanation for every proposed change (instructor review queue).

---

## 8. Data Models

### 8.1 User

```typescript
interface User {
  id: UUID;
  email: string;                   // encrypted at rest
  displayName: string;
  role: "learner" | "instructor" | "admin";
  orgId: UUID | null;
  createdAt: ISO8601Timestamp;
  lastActiveAt: ISO8601Timestamp;
}
```

### 8.2 LearnerProfile

```typescript
interface LearnerProfile {
  userId: UUID;
  goals: LearningGoal[];           // e.g. [{ domain: "ML", targetRole: "ML Engineer" }]
  weeklyAvailabilityHours: number;
  preferredFormats: ContentFormat[];
  competencyModel: CompetencyModel;
  onboardingCompletedAt: ISO8601Timestamp | null;
}

interface CompetencyModel {
  nodes: Record<KnowledgeNodeId, CompetencyEstimate>;
}

interface CompetencyEstimate {
  score: number;                   // 0.0 – 1.0
  confidence: number;              // 0.0 – 1.0 (Bayesian posterior)
  lastUpdatedAt: ISO8601Timestamp;
  evidenceSources: ("interview" | "quiz" | "exercise")[];
}
```

### 8.3 CurriculumPlan

```typescript
interface CurriculumPlan {
  id: UUID;
  learnerId: UUID;
  status: "draft" | "active" | "completed" | "archived";
  units: CurriculumUnit[];
  weeklySchedule: WeeklySchedule;
  rationale: string;               // plain-language explanation
  version: number;                 // incremented on each Adaptor revision
  createdAt: ISO8601Timestamp;
  updatedAt: ISO8601Timestamp;
}

interface CurriculumUnit {
  id: UUID;
  knowledgeNodeId: KnowledgeNodeId;
  title: string;
  estimatedDurationMinutes: number;
  difficulty: 1 | 2 | 3 | 4 | 5;
  prerequisites: UUID[];
  status: "locked" | "available" | "in_progress" | "mastered" | "skipped";
  instructorLocked: boolean;
}
```

### 8.4 LessonContent

```typescript
interface LessonContent {
  id: UUID;
  unitId: UUID;
  learnerId: UUID;
  format: "explain" | "example" | "exercise";
  body: string;                    // Markdown
  quiz: Quiz | null;
  codeExercise: CodeExercise | null;
  generatedAt: ISO8601Timestamp;
  cacheKey: string;                // SHA256(unitId + profileHash)
}

interface Quiz {
  questions: QuizQuestion[];
}

interface QuizQuestion {
  id: UUID;
  prompt: string;
  type: "multiple_choice" | "short_answer" | "true_false";
  options: string[] | null;
  correctAnswer: string;
  explanation: string;
}

interface CodeExercise {
  instructions: string;
  starterCode: string;
  testCases: TestCase[];
  hints: string[];                 // ordered, progressive (3 levels)
  modelSolution: string;
}
```

### 8.5 AssessmentResult

```typescript
interface AssessmentResult {
  id: UUID;
  learnerId: UUID;
  unitId: UUID;
  contentId: UUID;
  score: number;                   // 0.0 – 1.0
  passed: boolean;                 // score >= masteryThreshold
  feedback: string;
  attemptNumber: number;
  hintsUsed: number;
  timeSpentSeconds: number;
  submittedAt: ISO8601Timestamp;
}
```

### 8.6 TaskLedger (Agent Audit Trail)

```typescript
interface TaskLedgerEntry {
  id: UUID;
  sessionId: UUID;
  traceId: UUID;
  agentName: string;
  taskType: string;
  inputHash: string;               // SHA256 of input payload
  outputHash: string;              // SHA256 of output payload
  status: "pending" | "running" | "success" | "failed" | "retried";
  latencyMs: number;
  tokensUsed: number;
  modelId: string;
  createdAt: ISO8601Timestamp;
  completedAt: ISO8601Timestamp | null;
  errorMessage: string | null;
}
```

---

## 9. API Contracts

### 9.1 Authentication

All endpoints require a `Bearer <JWT>` header unless marked public.
JWT payload: `{ sub: userId, role, orgId, exp }`.

### 9.2 Core Endpoints

#### `POST /v1/sessions`
Start a new learner session (triggers Orchestrator → Intake Agent).

**Request:**
```json
{ "goalDescription": "I want to learn machine learning for NLP tasks" }
```

**Response `202 Accepted`:**
```json
{
  "sessionId": "uuid",
  "streamUrl": "wss://api.ace.app/v1/sessions/{sessionId}/stream"
}
```

---

#### `GET /v1/sessions/{sessionId}`
Retrieve session state.

**Response `200 OK`:**
```json
{
  "sessionId": "uuid",
  "status": "ACTIVE",
  "curriculumPlan": { "..." : "..." },
  "currentUnitId": "uuid"
}
```

---

#### `POST /v1/sessions/{sessionId}/messages`
Send a learner message within an active session.

**Request:**
```json
{ "content": "I'm ready for the next lesson" }
```

**Response `202 Accepted`** — streaming response via WebSocket.

---

#### `GET /v1/curriculum/{planId}`
Retrieve full curriculum plan with all units.

---

#### `GET /v1/lessons/{unitId}`
Retrieve (or trigger generation of) lesson content for a unit.

**Query params:** `format=explain|example|exercise`

---

#### `POST /v1/assessments`
Submit a quiz or exercise answer.

**Request:**
```json
{
  "contentId": "uuid",
  "unitId": "uuid",
  "response": "...",
  "timeSpentSeconds": 120
}
```

**Response `200 OK`:**
```json
{
  "score": 0.85,
  "passed": true,
  "feedback": "...",
  "nextAction": { "type": "NEXT_UNIT", "unitId": "uuid" }
}
```

---

#### `GET /v1/instructors/{instructorId}/review-queue`
Returns agent-generated content pending instructor approval.

---

#### `PATCH /v1/instructors/review/{itemId}`
Approve, reject, or edit a review queue item.

**Request:**
```json
{ "action": "approve" | "reject" | "edit", "editedContent": "..." }
```

---

### 9.3 WebSocket Events

| Event | Direction | Payload |
|-------|-----------|---------|
| `agent.thinking` | Server → Client | `{ agentName, status }` |
| `lesson.chunk` | Server → Client | `{ chunk: string }` (streaming) |
| `lesson.complete` | Server → Client | `{ contentId, lessonContent }` |
| `assessment.result` | Server → Client | `AssessmentResult` |
| `plan.updated` | Server → Client | `{ diff: CurriculumDiff, rationale }` |
| `session.error` | Server → Client | `{ code, message }` |

---

## 10. Tech Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Frontend | React 19 + TypeScript | Component model, strong ecosystem |
| Mobile | React Native (Expo) | Code sharing with web |
| API Server | FastAPI (Python 3.12) | Native async, excellent LLM library support |
| Real-time | Socket.IO + Redis Pub/Sub | Proven WebSocket scalability |
| Orchestration | Claude claude-opus-4-6 (Anthropic API) + custom agent framework | Best-in-class reasoning for curriculum design |
| Agent Workers | Python workers on Celery | Mature async task queue |
| Message Bus | Redis Streams | Low-latency, ordered, consumer groups |
| Primary DB | PostgreSQL 16 (via Supabase or RDS) | ACID, JSONB for flexible schemas |
| Vector Store | pgvector (embedded in Postgres) | Collocated semantic search; upgrade to Pinecone at scale |
| Cache | Redis | Session state, content cache |
| Object Storage | AWS S3 / Cloudflare R2 | Syllabus uploads, generated assets |
| Code Sandbox | Firecracker microVMs (via Dagger or Modal) | Secure isolated execution |
| Auth | Supabase Auth or Auth0 | SSO, JWT, OAuth2 |
| Observability | OpenTelemetry → Grafana + Tempo + Loki | Unified traces, metrics, logs |
| CI/CD | GitHub Actions + Docker | Standard |
| Infrastructure | Terraform + AWS ECS (Fargate) | Container-native, scales to zero |

---

## 11. Security

### 11.1 Prompt Injection Mitigation

- All user-provided content is passed to agents via structured `<user_input>` XML tags, never interpolated directly into system prompts.
- Agent outputs are validated against a JSON schema before being accepted; free-text fields are length-limited.
- A dedicated prompt-guard layer (rule-based + classifier) pre-screens user messages for injection patterns before they reach the Orchestrator.

### 11.2 Code Execution Sandbox

- Learner code runs in single-use Firecracker microVMs with no network access, 256 MB RAM cap, and a 10-second CPU timeout.
- The sandbox runs as an unprivileged user; the host filesystem is read-only.
- All sandbox invocations are logged with input/output hashes for audit.

### 11.3 Data Privacy

- PII (email, display name) is stored in an isolated `users` table with field-level encryption (pgcrypto AES-256).
- Curriculum content and assessment results reference `userId` only; they are not joined to PII in application queries.
- Learner data is tenant-isolated by `orgId`; row-level security (RLS) is enforced at the database level.
- GDPR right-to-erasure is implemented as a soft-delete with a 30-day purge job.

### 11.4 LLM API Security

- The Anthropic API key is stored in AWS Secrets Manager; injected at runtime, never in code or `.env` files committed to version control.
- Per-learner token budgets are enforced at the Orchestrator to prevent runaway costs.

---

## 12. Testing Strategy

### 12.1 Unit Tests
- All pure functions (scoring, scheduling, graph algorithms) must have ≥ 90% branch coverage.
- Agent prompt templates are tested with snapshot tests against a mocked LLM that returns deterministic responses.

### 12.2 Integration Tests
- Each agent's end-to-end flow (input → LLM call → structured output) is tested against a real LLM with a fixed seed where supported, or recorded cassettes (VCR pattern) otherwise.
- Database migrations are tested against a real PostgreSQL instance (no mocks).

### 12.3 Contract Tests
- API contracts are validated with Pact (consumer-driven contract testing) between the frontend and the API server.

### 12.4 End-to-End Tests
- Playwright tests cover the four critical user journeys:
  1. New learner onboarding → first lesson delivered.
  2. Learner fails quiz → remediation lesson generated.
  3. Learner aces diagnostic → unit skipped.
  4. Instructor approves review queue item → content published.

### 12.5 Adversarial / Safety Tests
- A dedicated test suite attempts prompt injection via all user-facing input surfaces and asserts the guard layer blocks them.
- Code sandbox escape attempts are tested quarterly.

### 12.6 Load Tests
- k6 load test simulating 1,000 concurrent sessions, asserting P99 latencies meet NFR-P-03.
- Run on every release candidate in a staging environment.

---

## 13. Deployment & Infrastructure

### 13.1 Environments

| Environment | Purpose | Data |
|-------------|---------|------|
| `local` | Developer workstation (Docker Compose) | Synthetic seed data |
| `staging` | Pre-production integration testing | Anonymized production copy |
| `production` | Live system | Real learner data |

### 13.2 Container Layout (Docker Compose / ECS)

```
Services:
  api          – FastAPI application server (2+ replicas)
  worker       – Celery agent workers (4+ replicas, auto-scale)
  redis        – Redis (ElastiCache in prod)
  postgres     – PostgreSQL (RDS in prod)
  sandbox      – Code execution service (isolated VPC subnet)
  frontend     – React static assets (CloudFront CDN)
```

### 13.3 CI/CD Pipeline

```
Push → Lint + Type Check → Unit Tests → Build Docker Images
     → Integration Tests → Contract Tests → Push to ECR
     → Deploy to Staging → E2E Tests → Manual Gate
     → Deploy to Production → Smoke Tests → Rollback on failure
```

---

## 14. Milestones

### Phase 1 — Foundation (Weeks 1–4)
- [ ] Repository setup, CI/CD pipeline, local Docker Compose environment.
- [ ] User auth (email + Google SSO), basic user/org data models, API scaffold.
- [ ] Orchestrator Agent + Intake Agent: onboarding interview → `LearnerProfile`.
- [ ] Frontend: onboarding flow (conversational UI).

### Phase 2 — Core Loop (Weeks 5–8)
- [ ] Planner Agent: `LearnerProfile` → `CurriculumPlan`.
- [ ] Content Agent: `explain` and `example` lesson formats.
- [ ] Assessor Agent: multiple-choice and short-answer quiz evaluation.
- [ ] Frontend: curriculum view, lesson reader, quiz UI.

### Phase 3 — Adaptation & Exercises (Weeks 9–12)
- [ ] Adaptor Agent: post-unit curriculum adjustment.
- [ ] Content Agent: `exercise` format with code sandbox integration.
- [ ] Assessor Agent: code exercise evaluation.
- [ ] Frontend: code editor with hint/solution UI.

### Phase 4 — Instructor & Admin (Weeks 13–16)
- [ ] Syllabus upload and Planner Agent seed integration.
- [ ] Instructor review queue UI.
- [ ] Admin dashboard: cohort analytics, user management.
- [ ] SAML 2.0 SSO.

### Phase 5 — Hardening & Scale (Weeks 17–20)
- [ ] Load testing to 1,000 concurrent sessions; resolve bottlenecks.
- [ ] Prompt injection adversarial test suite.
- [ ] GDPR compliance: data export, erasure.
- [ ] Observability dashboards (Grafana).
- [ ] Beta launch with a cohort of 50–100 real learners.

---

## 15. Open Questions

| # | Question | Owner | Decision Needed By |
|---|----------|-------|-------------------|
| OQ-1 | What domain knowledge graph(s) do we seed the system with at launch? (Hand-curated vs. LLM-generated vs. licensed ontology) | Product | Phase 1 end |
| OQ-2 | What is the mastery threshold — fixed at 70% or per-unit configurable by instructor? | Product | Phase 2 start |
| OQ-3 | Should the vector store be pgvector (simpler) or a dedicated service (Pinecone) from day one, given projected content volume? | Engineering | Phase 1 end |
| OQ-4 | What is the maximum per-session token budget, and how do we expose cost to the learner/org? | Product + Finance | Phase 2 end |
| OQ-5 | Do we support learner-uploaded reference materials (PDFs, notes) as RAG context for the Content Agent in v1? | Product | Phase 3 start |
| OQ-6 | What is the data retention policy for assessment responses? (Compliance, GDPR) | Legal | Phase 4 start |
| OQ-7 | Should the Adaptor Agent require instructor approval before curriculum changes go live, or apply them immediately? | Product | Phase 3 start |

---

*End of specification.*
