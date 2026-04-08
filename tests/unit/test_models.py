"""
Tests for SQLAlchemy models (US-003).

Sprint 1 acceptance criteria:
  - All models can be instantiated
  - Models can be persisted to the in-memory SQLite database
  - Foreign key relationships work
  - All tables are created by Base.metadata.create_all
"""
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from packages.db.models import (
    AceSession,
    AssessmentResult,
    CurriculumPlan,
    CurriculumUnit,
    KnowledgeNode,
    LearnerProfile,
    LessonContent,
    Organization,
    TaskLedgerEntry,
    User,
)


@pytest.mark.asyncio
async def test_create_organization(db_session: AsyncSession) -> None:
    org = Organization(
        id=uuid.uuid4(),
        name="Acme Corp",
        slug="acme-corp",
    )
    db_session.add(org)
    await db_session.flush()

    result = await db_session.execute(select(Organization).where(Organization.slug == "acme-corp"))
    fetched = result.scalar_one()
    assert fetched.name == "Acme Corp"


@pytest.mark.asyncio
async def test_create_user_with_org(db_session: AsyncSession) -> None:
    org = Organization(id=uuid.uuid4(), name="Test Org", slug="test-org")
    db_session.add(org)
    await db_session.flush()

    user = User(
        id=uuid.uuid4(),
        email="learner@test.com",
        display_name="Test Learner",
        role="learner",
        org_id=org.id,
        email_verified=False,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    result = await db_session.execute(select(User).where(User.email == "learner@test.com"))
    fetched = result.scalar_one()
    assert fetched.role == "learner"
    assert fetched.org_id == org.id


@pytest.mark.asyncio
async def test_create_knowledge_node(db_session: AsyncSession) -> None:
    node = KnowledgeNode(
        id=uuid.uuid4(),
        label="Linear Algebra Basics",
        domain="data_science",
        depth_level=1,
        prerequisites_json="[]",
    )
    db_session.add(node)
    await db_session.flush()

    result = await db_session.execute(
        select(KnowledgeNode).where(KnowledgeNode.domain == "data_science")
    )
    fetched = result.scalar_one()
    assert fetched.label == "Linear Algebra Basics"


@pytest.mark.asyncio
async def test_create_learner_profile(db_session: AsyncSession) -> None:
    user = User(
        id=uuid.uuid4(),
        email="profile@test.com",
        display_name="Profile User",
        role="learner",
        email_verified=True,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    profile = LearnerProfile(
        user_id=user.id,
        goals_json='[{"domain": "data_science", "targetRole": "ML Engineer"}]',
        weekly_availability_hours=10.0,
        preferred_formats_json='["text", "exercise"]',
        competency_model_json='{"nodes": {}}',
        needs_replanning=False,
    )
    db_session.add(profile)
    await db_session.flush()

    result = await db_session.execute(
        select(LearnerProfile).where(LearnerProfile.user_id == user.id)
    )
    fetched = result.scalar_one()
    assert fetched.weekly_availability_hours == 10.0


@pytest.mark.asyncio
async def test_create_curriculum_plan_with_units(db_session: AsyncSession) -> None:
    user = User(
        id=uuid.uuid4(),
        email="plan@test.com",
        display_name="Plan User",
        role="learner",
        email_verified=True,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    plan = CurriculumPlan(
        id=uuid.uuid4(),
        learner_id=user.id,
        status="draft",
        rationale="Starting with fundamentals",
        version=1,
    )
    db_session.add(plan)
    await db_session.flush()

    unit1 = CurriculumUnit(
        id=uuid.uuid4(),
        plan_id=plan.id,
        title="Python Basics",
        estimated_duration_minutes=60,
        difficulty=1,
        status="available",
        instructor_locked=False,
        position=0,
    )
    unit2 = CurriculumUnit(
        id=uuid.uuid4(),
        plan_id=plan.id,
        title="Data Structures",
        estimated_duration_minutes=90,
        difficulty=2,
        status="locked",
        instructor_locked=False,
        position=1,
    )
    db_session.add_all([unit1, unit2])
    await db_session.flush()

    result = await db_session.execute(
        select(CurriculumUnit).where(CurriculumUnit.plan_id == plan.id)
    )
    units = result.scalars().all()
    assert len(units) == 2


@pytest.mark.asyncio
async def test_create_ace_session(db_session: AsyncSession) -> None:
    user = User(
        id=uuid.uuid4(),
        email="session@test.com",
        display_name="Session User",
        role="learner",
        email_verified=True,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    session = AceSession(
        id=uuid.uuid4(),
        user_id=user.id,
        state="INITIAL",
        reengagement_email_count=0,
    )
    db_session.add(session)
    await db_session.flush()

    result = await db_session.execute(
        select(AceSession).where(AceSession.user_id == user.id)
    )
    fetched = result.scalar_one()
    assert fetched.state == "INITIAL"


@pytest.mark.asyncio
async def test_create_task_ledger_entry(db_session: AsyncSession) -> None:
    user = User(
        id=uuid.uuid4(),
        email="ledger@test.com",
        display_name="Ledger User",
        role="learner",
        email_verified=True,
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    session = AceSession(
        id=uuid.uuid4(),
        user_id=user.id,
        state="ONBOARDING",
        reengagement_email_count=0,
    )
    db_session.add(session)
    await db_session.flush()

    entry = TaskLedgerEntry(
        id=uuid.uuid4(),
        session_id=session.id,
        trace_id=str(uuid.uuid4()),
        agent_name="intake",
        task_type="competency_elicitation",
        input_hash="a" * 64,
        status="pending",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(entry)
    await db_session.flush()

    result = await db_session.execute(
        select(TaskLedgerEntry).where(TaskLedgerEntry.session_id == session.id)
    )
    fetched = result.scalar_one()
    assert fetched.agent_name == "intake"
    assert fetched.status == "pending"


@pytest.mark.asyncio
async def test_all_tables_created(db_engine) -> None:
    """Verify all expected tables exist in the schema."""
    from sqlalchemy import inspect

    async with db_engine.connect() as conn:
        table_names = await conn.run_sync(
            lambda sync_conn: inspect(sync_conn).get_table_names()
        )

    expected = {
        "organizations",
        "users",
        "knowledge_nodes",
        "learner_profiles",
        "curriculum_plans",
        "curriculum_units",
        "curriculum_plan_versions",
        "ace_sessions",
        "lesson_content",
        "assessment_results",
        "task_ledger",
    }
    assert expected.issubset(set(table_names)), f"Missing tables: {expected - set(table_names)}"
