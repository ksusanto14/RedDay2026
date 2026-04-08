## Story / Issue

Closes #<!-- GitHub issue number -->  
Story ID: <!-- US-NNN -->  
Epic: <!-- EPIC-NN · Title -->

---

## What Changed and Why

<!-- Explain *why* this change was made, not just what. Link to the spec section or discussion if relevant. -->

---

## Type of Change

- [ ] New feature (non-breaking)
- [ ] Bug fix (non-breaking)
- [ ] Breaking change (requires migration or coordinated deploy)
- [ ] Infrastructure / DevOps
- [ ] Refactor (no behavior change)
- [ ] Security fix
- [ ] Test-only change

---

## Acceptance Criteria Checklist

<!-- Copy the ACs from the GitHub issue and check them off here -->

- [ ] AC 1
- [ ] AC 2
- [ ] AC 3

---

## Testing

- [ ] Unit tests added/updated — coverage maintained ≥ 90% on changed files
- [ ] Integration tests updated (if touching agent/DB/Redis logic)
- [ ] Contract tests updated (if changing an API endpoint signature)
- [ ] Manual test performed in local Docker Compose environment
- [ ] Edge cases covered: _describe them_

**Test command to verify:**
```bash
# e.g.:
pytest tests/unit/test_intake_agent.py -v
pytest tests/integration/test_curriculum_flow.py -v
```

---

## Security Checklist

_Complete for any PR touching auth, agents, user input, or data access._

- [ ] No secrets, API keys, or credentials in this diff (`git-secrets` scan passed)
- [ ] User inputs are sanitized / validated before use
- [ ] No new PII logged in plaintext
- [ ] Agent prompts use `<user_input>` XML delimiters (not string interpolation)
- [ ] New endpoints have RBAC middleware applied
- [ ] DB queries respect RLS policies

---

## Database Changes

_Complete if this PR includes migrations._

- [ ] Migration is reversible (`downgrade` script tested)
- [ ] Migration tested against a real PostgreSQL instance in CI
- [ ] No full-table locks on tables > 10K rows (or migration is online-safe)
- [ ] Alembic migration file committed: `alembic/versions/XXXX_description.py`

---

## Deployment Notes

<!-- Any special steps needed to deploy this? Config changes, feature flags, seed data, etc. -->

---

## Screenshots / Recordings

<!-- For frontend changes, attach a screenshot or Loom recording. -->

---

## Reviewer Focus Areas

<!-- Tell the reviewer where to spend their attention. -->

- [ ] Logic correctness in `path/to/file.py:line`
- [ ] Security implications of `...`
- [ ] Performance of `...`
