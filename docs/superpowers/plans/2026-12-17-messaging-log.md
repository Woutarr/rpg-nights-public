# Messaging Log Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give org admins an Admin → Messaging → Log page listing every channel send (scheduled and test) with outcome, error and the exact text sent.

**Architecture:** Reuse `org_message_runs` as the log. Add an `is_test` flag, record test sends as runs, keep test runs out of scheduler dedup, extend the existing `/messaging/runs` API with filters, paging and detail fields, purge rows older than 90 days on the scheduler tick, and add a Next.js admin page with a detail side panel.

**Tech Stack:** FastAPI, SQLAlchemy async, Alembic, pytest; Next.js App Router, next-intl, Tailwind, Jest + Testing Library.

**Spec:** `docs/superpowers/specs/2026-12-17-messaging-log-design.md`

## Global Constraints

- Visible only to org ADMIN or SUPER_ADMIN (`assert_same_organization`).
- Never expose secrets (webhook URLs, bot tokens, WhatsApp session data) in run rows or API responses.
- Retention: delete runs with `created_at` older than **90 days**.
- Times shown in the organisation's IANA timezone; stored in UTC.
- UI strings in `frontend/messages/en.json` and `nl.json`.
- Update `backend/doc/database-schema.mmd` for the schema change.
- Backend tests: `make test-backend`; frontend tests: `docker compose run --rm sl-frontend npm test -- <path>`.

## Review Focus

1. A test send on the same day as the scheduled digest must not block the real send (dedup ignores `is_test`). Covered in Task 2.
2. A failed test send must still be logged, with the error. Covered in Task 2.
3. INTERNAL bookkeeping rows must not appear in the default log listing. Covered in Task 3.
4. Org A's admin must get 403 on org B's log. Covered in Task 3.
5. Empty state: an org with no runs shows a friendly empty message, not a blank table. Covered in Task 5.

---

### Task 1: `is_test` column

**Files:**
- Create: `backend/alembic/versions/d9e0f1a2b346_message_runs_is_test.py` (down_revision `c8d9e0f1a235`)
- Modify: `backend/app/domain/messaging/entity.py` (`OrgMessageRun.is_test: Mapped[bool]`, `default=False`, `server_default=false()`, indexed together with nothing; plain column)
- Modify: `backend/doc/database-schema.mmd`

- [ ] Add the migration (`op.add_column("org_message_runs", sa.Column("is_test", sa.Boolean(), nullable=False, server_default=sa.false()))`, downgrade drops it) and the entity field.
- [ ] Run `make db-migrate` and `make db-fixtures`; expect both to succeed.
- [ ] Commit.

### Task 2: Record test sends; dedup ignores tests

**Files:**
- Create: `backend/app/services/messaging/test_send_log.py`
- Modify: `backend/app/infrastructure/messaging_repository.py`
- Modify: `discord_integration_service.py`, `whatsapp_integration_service.py`, `telegram_integration_service.py` (`send_test`)
- Test: `backend/tests/services/test_messaging_test_send_log.py`

**Interfaces:**
- Produces: `async def record_test_send(repo: MessagingRepository, *, organization_id: UUID, channel: MessageChannel, tz_name: str, content: str, error: str | None, now_utc: datetime) -> OrgMessageRun`. Creates a run with `message_type=OPEN_SEAT_DIGEST`, `is_test=True`, `run_local_date` = today in `tz_name`, `window_start=window_end=now_utc`, `table_ids=[]`, `parts=[content]`, `parts_sent=1 if error is None else 0`, `attempts=1`, `outcome=SENT` or `FAILED`, `error`.
- `create_run(..., is_test: bool = False)`.
- `get_run_for_local_date`, `get_latest_run`, `get_retrying_run` add `OrgMessageRun.is_test.is_(False)`.

- [ ] Write failing tests:
  - `test_record_test_send_success`: outcome `SENT`, `is_test is True`, `parts == ["hello"]`, `error is None`.
  - `test_record_test_send_failure`: `error="boom"` → outcome `FAILED`, `parts_sent == 0`.
  - `test_test_run_does_not_block_scheduled_dedup`: after `record_test_send` for DISCORD today, `repo.get_run_for_local_date(org, OPEN_SEAT_DIGEST, DISCORD, today)` is `None`.
  - `test_discord_send_test_logs_run`: `DiscordIntegrationService(client=<fake that raises>).send_test(...)` leaves one `is_test` run with outcome `FAILED` and the error. Use the existing Discord test fixtures (`tests/services/test_discord_integration*.py`) for setup.
- [ ] Run them; expect failures (no module / no column filter).
- [ ] Implement `record_test_send` and the repository filters. In each `send_test`, call `record_test_send` in both the success and the failure branch with the exact content sent, before the service commits.
- [ ] Run the tests above plus `tests/services/test_discord_scheduler.py`; expect PASS.
- [ ] Commit.

### Task 3: Log API with filters and paging

**Files:**
- Modify: `backend/app/domain/messaging/schemas.py`, `messaging_repository.py`, `messaging_service.py`, `api/v1/endpoint/messaging.py`
- Test: `backend/tests/api/v1/test_messaging_log.py`

**Interfaces:**
- `MessageRunRead` adds `parts: List[str] = []`, `parts_sent: int`, `attempts: int`, `next_attempt_at: Optional[datetime]`, `is_test: bool`.
- New `MessageRunPage(BaseModel)`: `items: List[MessageRunRead]`, `total: int`.
- Repo: `list_runs_page(organization_id, *, channel: str | None, outcome: str | None, message_type: str | None, include_internal: bool, limit: int, offset: int) -> tuple[list[OrgMessageRun], int]`, ordered `created_at desc`.
- `GET /organizations/{id}/messaging/runs?channel=&outcome=&message_type=&include_internal=false&limit=50&offset=0` → `MessageRunPage`. `limit` is capped at 200.
- `/messages/{type}/runs` keeps returning `List[MessageRunRead]`.

- [ ] Write failing tests:
  - `test_log_excludes_internal_by_default`: seed INTERNAL plus DISCORD runs → only DISCORD in `items`; `total == 1`.
  - `test_log_filters_by_channel_and_outcome`: seeded WHATSAPP/SENT, DISCORD/FAILED; `?channel=DISCORD&outcome=FAILED` → one item.
  - `test_log_paging`: 3 runs, `limit=2&offset=2` → 1 item, `total == 3`.
  - `test_log_returns_parts_and_is_test`: the item has `parts == ["text"]` and `is_test`.
  - `test_log_forbidden_for_other_org_admin` → 403.
  - `test_log_forbidden_for_member` → 403.
- [ ] Run them; expect failures.
- [ ] Implement.
- [ ] Run them; expect PASS.
- [ ] Commit.

### Task 4: 90-day retention

**Files:**
- Modify: `messaging_repository.py` (`async def delete_runs_before(self, cutoff: datetime) -> int`)
- Modify: `backend/app/services/messaging/scheduler.py` (`RUN_RETENTION = timedelta(days=90)`; `async def purge_old_runs(db: AsyncSession, now_utc: datetime | None = None) -> int` deletes and commits)
- Modify: `backend/app/main.py` (call `purge_old_runs(session)` in `_messaging_scheduler_worker` after `run_due_retries`)
- Test: `backend/tests/services/test_discord_scheduler.py`

- [ ] Write failing test `test_purge_old_runs_deletes_only_older_than_90_days`: runs with `created_at` at now−91d and now−89d → returns 1, and only the 89-day run remains.
- [ ] Run it; expect FAIL.
- [ ] Implement.
- [ ] Run it; expect PASS. Then run the full suite with `make test-backend`; expect all to pass.
- [ ] Commit.

### Task 5: Admin log page

**Files:**
- Modify: `frontend/src/lib/api/endpoints/messaging.ts` (extend `MessageRun` with `parts: string[]`, `parts_sent`, `attempts`, `next_attempt_at`, `is_test`; add `MessageRunPage`; change `listRuns(organizationId, params: { channel?, outcome?, messageType?, limit?, offset? })` → `MessageRunPage`)
- Create: `frontend/src/app/[locale]/admin/messaging/log/page.tsx`
- Create: `frontend/src/components/admin/messaging/MessageRunDetail.tsx`
- Modify: `frontend/src/components/admin/AdminSidebar.tsx` (Messaging group: `{ href: '/admin/messaging/log', label: t('messagingLogNav') }`)
- Modify: `frontend/messages/en.json`, `nl.json` (`SuperAdmin.messagingLogNav`; `MessagingLog.*` namespace)
- Test: `frontend/src/app/[locale]/admin/messaging/log/__tests__/page.test.tsx`, `frontend/src/components/admin/messaging/__tests__/MessageRunDetail.test.tsx`, update `AdminSidebar.test.tsx`

**Behaviour:** Org scope comes from `useAdminOrgScope` (same as `messaging/messages/page.tsx`). Columns: time (org timezone), channel, message type, outcome badge (SENT green, FAILED red, RETRYING amber, SKIPPED_* grey), a "Test" badge when `is_test`, and the error truncated to one line. Filters: three selects (channel / outcome / message type) and "Load more" paging (50 per page). Clicking a row opens `MessageRunDetail` beside the list (stacked on narrow screens, like Session log): every part in a `<pre>` with wrapping, "Parts sent: x/y", attempts, next retry time, and the full error. Empty state: `MessagingLog.empty`.

- [ ] Write failing tests:
  - page: renders rows from mocked `messagingApi.listRuns`; shows the `empty` text when `items` is empty; changing the channel select calls `listRuns` with `{ channel: 'DISCORD' }`; clicking a row shows the detail with the part text.
  - detail: shows "Test" for `is_test`; shows `2/3` for `parts_sent=2, parts=[a,b,c]`; shows the error.
  - sidebar: the Messaging group contains `messagingLogNav`.
- [ ] Run them; expect failures.
- [ ] Implement.
- [ ] Run the frontend suite; expect PASS. Rebuild (`make build && make up`) and check the page in the browser with seeded data.
- [ ] Update `doc/roles-and-permissions.md` (Messaging → Log in the admin navigation section).
- [ ] Commit, push, and open the PR against `Woutarr/rpg-nights`.
