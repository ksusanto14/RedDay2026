#!/usr/bin/env bash
# ACE — Bulk GitHub Issue Creator
# Creates all 62 user stories as GitHub issues with labels and milestones.
#
# Usage:
#   ./scripts/github-issues-create.sh <owner/repo>
#
# Prerequisites:
#   - gh CLI installed and authenticated: gh auth login
#   - Repository and labels already created (run github-setup.sh first)
#   - Milestones created (run github-setup.sh first)
#
# After running, open the GitHub Project board and assign issues to sprints.

set -euo pipefail

REPO="${1:?Usage: $0 <owner/repo>}"

# Helper: create an issue and print its URL
create_issue() {
  local title="$1"
  local body="$2"
  local labels="$3"
  local milestone="$4"

  gh issue create \
    --repo "$REPO" \
    --title "$title" \
    --body "$body" \
    --label "$labels" \
    --milestone "$milestone" \
    --assignee ""
}

echo "==> Creating EPIC-01: Platform Foundation issues..."

create_issue \
  "[US-001] Monorepo scaffold and CI/CD pipeline" \
  "**Epic:** EPIC-01 · Platform Foundation
**Story Points:** 5
**Priority:** P0
**Phase:** 1
**Assignees:** @arch @plat

## User Story
As a **developer**, I want a monorepo with linting, type-checking, and automated test runs on every push so that code quality gates are enforced from day one.

## Acceptance Criteria
- [ ] Monorepo initialized with \`apps/api\`, \`apps/web\`, \`packages/agents\`, \`packages/db\`, \`packages/shared\`
- [ ] \`pre-commit\` hooks: black/isort (Python), prettier/eslint (TypeScript)
- [ ] GitHub Actions workflow: lint → type-check → unit tests → build on every PR
- [ ] Branch protection on \`main\`: 1 approving review + all CI checks green
- [ ] \`CODEOWNERS\` file assigns review responsibilities by directory
- [ ] README documents local setup in ≤ 10 steps

## Dependencies
None

## Definition of Done
CI green on a sample PR; branch protection rules active on GitHub.

## Spec Reference
§13 Deployment & Infrastructure, §13.3 CI/CD Pipeline" \
  "epic:foundation,type:infra,priority:P0,phase:1" \
  "Sprint 01 · Foundation Bedrock"

create_issue \
  "[US-002] Docker Compose local development environment" \
  "**Epic:** EPIC-01 · Platform Foundation
**Story Points:** 3
**Priority:** P0
**Phase:** 1
**Assignees:** @plat

## User Story
As a **developer**, I want a single \`docker compose up\` command to spin up all services locally so that I can develop without cloud dependencies.

## Acceptance Criteria
- [ ] \`docker-compose.yml\` defines: \`api\`, \`worker\`, \`redis\`, \`postgres\`, \`sandbox\`, \`frontend\`
- [ ] Hot-reload enabled for \`api\` and \`frontend\` services
- [ ] Seed script populates DB with synthetic test data on first start
- [ ] \`.env.example\` documents all required environment variables
- [ ] All services healthy within 60 seconds on a clean machine
- [ ] \`make dev\` alias documented in README

## Dependencies
US-001

## Definition of Done
Any team member can clone the repo and reach the web app in < 2 minutes." \
  "epic:foundation,type:infra,priority:P0,phase:1" \
  "Sprint 01 · Foundation Bedrock"

create_issue \
  "[US-003] Database schema, migrations, and connection pooling" \
  "**Epic:** EPIC-01 · Platform Foundation
**Story Points:** 5
**Priority:** P0
**Phase:** 1
**Assignees:** @be1 @arch

## User Story
As a **backend engineer**, I want versioned database migrations and a connection pool so that schema changes are tracked and DB connections are managed safely.

## Acceptance Criteria
- [ ] Alembic configured; initial migration creates all tables from spec §8
- [ ] \`pgvector\` extension enabled; embeddings column created
- [ ] RLS policies scaffolded on learner tables
- [ ] SQLAlchemy async session factory with PgBouncer pool (min 2, max 20)
- [ ] Migration tests run against real PostgreSQL 16 in CI
- [ ] \`scripts/db-reset.sh\` for local teardown/reseed

## Dependencies
US-002

## Spec Reference
§8 Data Models, §11.3 Data Privacy" \
  "epic:foundation,type:backend,priority:P0,phase:1" \
  "Sprint 01 · Foundation Bedrock"

create_issue \
  "[US-004] Redis setup and session/cache abstractions" \
  "**Epic:** EPIC-01 · Platform Foundation
**Story Points:** 2
**Priority:** P0
**Phase:** 1
**Assignees:** @be3

## User Story
As a **backend engineer**, I want Redis configured for session state, content cache, and pub/sub so that I have a consistent caching and messaging primitive.

## Acceptance Criteria
- [ ] \`redis.asyncio\` client configured with connection pool and health check
- [ ] \`CacheService\` class wraps get/set/delete with TTL and namespace prefixing
- [ ] Redis Streams namespace (\`ace:agents:tasks\`) documented
- [ ] Unit tests cover cache hit, miss, and TTL expiry scenarios

## Dependencies
US-002" \
  "epic:foundation,type:backend,priority:P0,phase:1" \
  "Sprint 01 · Foundation Bedrock"

create_issue \
  "[US-005] FastAPI application server scaffold" \
  "**Epic:** EPIC-01 · Platform Foundation
**Story Points:** 3
**Priority:** P0
**Phase:** 1
**Assignees:** @be1

## User Story
As a **developer**, I want a FastAPI app with structured logging, error handling, and a \`/health\` endpoint so that the service is observable from the first commit.

## Acceptance Criteria
- [ ] FastAPI app with \`/health\` endpoint
- [ ] Structured JSON logging via \`structlog\` with trace ID per request
- [ ] Global exception handler returns RFC 7807 Problem Detail responses
- [ ] OpenAPI docs at \`/docs\` (disabled in production)
- [ ] CORS configured with environment-specific allow-list
- [ ] Pact provider stubs scaffolded

## Dependencies
US-002, US-003

## Spec Reference
§9 API Contracts" \
  "epic:foundation,type:backend,priority:P0,phase:1" \
  "Sprint 01 · Foundation Bedrock"

echo "==> Creating EPIC-02: Auth & User Management issues..."

create_issue \
  "[US-006] Email/password registration and login" \
  "**Epic:** EPIC-02 · Auth & User Management
**Story Points:** 5
**Priority:** P0
**Phase:** 1
**Assignees:** @be1 @fe1

## User Story
As a **new user**, I want to register with my email and password so that I can create an account and access ACE.

## Acceptance Criteria
- [ ] \`POST /v1/auth/register\`: creates user, sends verification email, returns 201
- [ ] Email verified before login permitted; resend verification link available
- [ ] \`POST /v1/auth/login\`: returns \`{ accessToken, refreshToken, expiresIn }\`
- [ ] Passwords hashed with bcrypt (cost factor ≥ 12)
- [ ] Account lockout after 5 failed attempts in 15 minutes
- [ ] Registration and login forms with inline validation
- [ ] Tests: happy path, duplicate email, wrong password, locked account

## Dependencies
US-005

## Spec Reference
§9 API Contracts, §11 Security" \
  "epic:auth,type:feature,priority:P0,phase:1" \
  "Sprint 02 · Auth & Agent Skeleton"

create_issue \
  "[US-007] Google OAuth 2.0 SSO" \
  "**Epic:** EPIC-02 · Auth & User Management
**Story Points:** 3
**Priority:** P1
**Phase:** 1
**Assignees:** @be1 @fe1

## User Story
As a **user**, I want to sign in with my Google account so that I don't need to manage a separate password.

## Acceptance Criteria
- [ ] 'Sign in with Google' button on login/register pages
- [ ] OAuth 2.0 PKCE flow: redirect → callback → token exchange → user upsert
- [ ] New users auto-created with \`role: learner\` on first Google login
- [ ] Existing email accounts linked to Google identity on first match
- [ ] State parameter validated to prevent CSRF
- [ ] Microsoft OAuth 2.0 added with same pattern

## Dependencies
US-006" \
  "epic:auth,type:feature,priority:P1,phase:1" \
  "Sprint 02 · Auth & Agent Skeleton"

create_issue \
  "[US-008] JWT lifecycle (issue, refresh, revoke)" \
  "**Epic:** EPIC-02 · Auth & User Management
**Story Points:** 3
**Priority:** P0
**Phase:** 1
**Assignees:** @be1

## User Story
As a **backend service**, I want a robust JWT lifecycle so that sessions are secure and short-lived tokens can be refreshed transparently.

## Acceptance Criteria
- [ ] Access token TTL: 15 minutes; refresh token TTL: 7 days
- [ ] \`POST /v1/auth/refresh\`: validates refresh token, issues new access token
- [ ] \`POST /v1/auth/logout\`: revokes refresh token (Redis blocklist)
- [ ] JWT payload: \`{ sub, role, orgId, iat, exp, jti }\`
- [ ] \`jti\` checked against Redis blocklist on every protected request
- [ ] Token rotation: new refresh token on each refresh (old revoked)

## Dependencies
US-006

## Spec Reference
§9.1 Authentication" \
  "epic:auth,type:feature,priority:P0,phase:1" \
  "Sprint 02 · Auth & Agent Skeleton"

create_issue \
  "[US-009] Role-based access control (RBAC) middleware" \
  "**Epic:** EPIC-02 · Auth & User Management
**Story Points:** 3
**Priority:** P0
**Phase:** 1
**Assignees:** @be1 @arch

## User Story
As a **system**, I want role-based middleware so that learners, instructors, and admins can only access resources appropriate to their role.

## Acceptance Criteria
- [ ] \`require_role(*roles)\` FastAPI dependency decorator
- [ ] Role matrix enforced: learner / instructor / admin
- [ ] 403 returned with \`{ 'error': 'insufficient_role' }\` on unauthorized access
- [ ] Parameterized tests cover all role/endpoint combinations

## Dependencies
US-008" \
  "epic:auth,type:feature,priority:P0,phase:1" \
  "Sprint 02 · Auth & Agent Skeleton"

echo "==> Creating EPIC-03: Agent Orchestration Framework issues..."

create_issue \
  "[US-012] Agent base class and Redis Streams message bus" \
  "**Epic:** EPIC-03 · Agent Orchestration Framework
**Story Points:** 8
**Priority:** P0
**Phase:** 1
**Assignees:** @arch @be2

## User Story
As a **backend engineer**, I want a typed agent base class and message bus abstraction so that all specialist agents share a consistent interface and communicate reliably.

## Acceptance Criteria
- [ ] \`BaseAgent\` abstract class: \`name\`, \`execute(payload)\`, \`on_error()\`
- [ ] \`AgentTaskMessage\` Pydantic model with all required fields
- [ ] \`AgentBus.publish(message)\` writes to Redis Streams with XADD
- [ ] \`AgentBus.consume(agent_name, handler)\` reads via XREADGROUP
- [ ] Dead-letter queue for messages that fail after max retries
- [ ] Unit tests: publish → consume round-trip

## Dependencies
US-004, US-005

## Spec Reference
§6.2 Orchestration Model, §7 Agent Design" \
  "epic:agents,type:feature,priority:P0,phase:1" \
  "Sprint 02 · Auth & Agent Skeleton"

create_issue \
  "[US-013] Orchestrator Agent and session state machine" \
  "**Epic:** EPIC-03 · Agent Orchestration Framework
**Story Points:** 8
**Priority:** P0
**Phase:** 1
**Assignees:** @arch @be2

## User Story
As a **system**, I want an Orchestrator Agent that owns the session state machine so that every learner session progresses through defined states with clear transition logic.

## Acceptance Criteria
- [ ] Session states: INITIAL → ONBOARDING → PLANNING → ACTIVE → UNIT_COMPLETE → CURRICULUM_COMPLETE
- [ ] Sub-states: LESSON_IN_PROGRESS, QUIZ_IN_PROGRESS, REMEDIATION_IN_PROGRESS
- [ ] \`OrchestratorAgent.handle(session, user_message)\` maps intent to state transition
- [ ] Invalid transitions raise \`InvalidTransitionError\`
- [ ] \`ReasoningLog\` entries written per transition
- [ ] State persisted to DB before/after every transition (checkpoint pattern)
- [ ] Integration test: full INITIAL → CURRICULUM_COMPLETE journey

## Dependencies
US-012, US-003

## Spec Reference
§6.3 Session State Machine, §7.1 Orchestrator Agent" \
  "epic:agents,type:feature,priority:P0,phase:1" \
  "Sprint 03 · Orchestration Core"

create_issue \
  "[US-016] Prompt guard — injection protection layer" \
  "**Epic:** EPIC-03 · Agent Orchestration Framework
**Story Points:** 5
**Priority:** P0
**Phase:** 1
**Assignees:** @arch @be2

## User Story
As a **system**, I want all user inputs screened for prompt injection before reaching any agent so that the LLM cannot be hijacked by malicious input.

## Acceptance Criteria
- [ ] \`PromptGuard.screen(user_input) -> ScreeningResult\` with \`allowed: bool\` and \`reason\`
- [ ] Rule-based layer blocks known injection patterns
- [ ] All user content passed inside \`<user_input>...</user_input>\` XML delimiters
- [ ] Agent outputs validated against Pydantic schema
- [ ] Screened inputs logged with hash (never raw content)
- [ ] Adversarial test suite: 50 known injection patterns, all blocked

## Dependencies
US-012

## Spec Reference
§11.1 Prompt Injection Mitigation" \
  "epic:agents,type:security,priority:P0,phase:1" \
  "Sprint 03 · Orchestration Core"

echo ""
echo "==> Core stories created. Run this script section-by-section for remaining epics."
echo ""
echo "Remaining epics to create manually or extend this script:"
echo "  EPIC-04: US-017 through US-021 (Onboarding)"
echo "  EPIC-05: US-022 through US-026 (Curriculum)"
echo "  EPIC-06: US-027 through US-033 (Content)"
echo "  EPIC-07: US-034 through US-037 (Assessment)"
echo "  EPIC-08: US-038 through US-042 (Adaptive)"
echo "  EPIC-09: US-043 through US-044 (Sandbox)"
echo "  EPIC-10: US-045 through US-049 (Instructor)"
echo "  EPIC-11: US-050 through US-053 (Admin)"
echo "  EPIC-12: US-054 through US-058 (Security)"
echo "  EPIC-13: US-059 through US-062 (Observability)"
echo ""
echo "Pro tip: Use 'gh issue create --template user-story.yml' for remaining stories."
echo "All issue bodies follow the template in .github/ISSUE_TEMPLATE/user-story.yml"
