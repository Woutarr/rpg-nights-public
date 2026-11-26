# Backend PRD implementation status (club nights)

> Last updated: 2026-11-26  
> Reference: [doc/PRD.md](/doc/PRD.md)

Convention-era features (exhibitions, partners, in-app notifications, GROG sync) were **removed**. This file tracks **club-night** scope only.

## Summary

| Area | Status |
|------|--------|
| Epic 0 — Platform admin | Implemented |
| Epic N — Org & venue setup | Implemented |
| Epic G — GM hosting | Implemented |
| Epic P — Player booking | Partial (waitlist works; per-series waitlist config pending) |
| Epic A — Auth & account | Implemented |
| Epic E — GDPR | Privacy consent only; export/deletion pending |

## Not implemented

| Feature | PRD | Issue |
|---------|-----|-------|
| Waitlist configuration (toggle / cap) | JS.P.3 | #70–#72 |
| Booking transactional emails | JS.P.2, JS.P.3 | (plan phase 1) |
| Multi-language booking emails | — | #41 (partial for auth only) |
| Data access / export | JS.E.* | #48 |
| Account deletion | JS.E.* | #49 |
| Data portability | JS.E.* | #50 |
| Consent management (preferences) | JS.E.* | #51 |
| Data retention transparency | JS.E.* | #52 |
| GDPR admin requests | JS.E.* | #53 |
| Data anonymization | JS.E.* | #54 |

## Implemented (high level)

- Organisations, memberships, venues, rooms, tables, night series & occurrences
- Night tables: draft → publish, overlap checks (GM & player), age gate, close table / payments
- Bookings: confirm, cancel, waitlist join/leave, automatic promotion (no overlap re-check yet)
- Game systems catalogue (search, merge, aliases)
- Auth: register, login, email verification (bookings gated), password reset, profile
- Admin API for users, orgs, night tables, stats
- Transactional auth emails (verification, reset, email change)

## Tests

API integration tests under `backend/tests/api/v1/`. Domain services under `backend/tests/services/`. Run `make test-backend`.