# Messaging log — design

## Why
Org admins need to see what the messaging integrations actually sent, and why
something did not arrive (or arrived repeatedly), without database access. The
2026-12-17 incident (WhatsApp digest resent every minute, Discord silent) would
have been obvious from such a log.

## Goals
- Admin → Messaging → **Log** page, scoped to the active organisation.
- Table, newest first: time (org timezone), channel, message type, outcome badge,
  short error. Filters: channel, outcome, message type.
- Row detail panel: full message text as sent, parts sent (e.g. 2/3), attempts,
  next retry time, full error.
- Skipped runs show their reason (nothing to send, destination not configured,
  previous post still retrying).
- **Send test** actions are logged too, labelled "Test".
- Log rows older than 90 days are deleted.

## Non-goals
- WhatsApp connection drops / session events (channel status stays on the
  Channels page).
- Retroactive data for runs lost before the scheduler fix (PR #18).

## Anti-goals
- Exposing secrets (webhook URLs, tokens) in the log.
- Visible to anyone other than org ADMIN or SUPER_ADMIN.

## Approaches
1. **Reuse `org_message_runs` (picked).** Every scheduled attempt already writes a
   row with outcome, error and rendered parts. Add an `is_test` flag, write test
   sends as runs, expose missing fields, add filters. Small schema change, one
   source of truth.
2. Separate `org_message_log` event table written at every step. More granular
   (one row per attempt), but duplicates run state and needs writes threaded
   through scheduler, retries and test endpoints.
3. Frontend-only over the existing `/messaging/runs` API. Cheapest, but cannot
   show message text, test sends or filters.

## Decided
- Data: `org_message_runs`, plus `is_test boolean default false`.
  Test sends create a run with `is_test=true`, `run_local_date` = today in org
  timezone, so they never count as "today's run" for dedup (dedup queries must
  exclude `is_test`).
- API: extend `GET /organizations/{id}/messaging/runs` with `channel`,
  `outcome`, `message_type` filters, `limit`/`offset`, exclude INTERNAL rows by
  default; response adds `parts`, `parts_sent`, `attempts`, `next_attempt_at`,
  `is_test`. Auth unchanged (org ADMIN / SUPER_ADMIN).
- Retention: scheduler tick deletes runs with `created_at` older than 90 days.
- UI: `/admin/messaging/log`, sidebar entry under Messaging, en + nl strings,
  inline side panel like Session log.

## Left to the builder
Exact component structure, badge colours, page size.
