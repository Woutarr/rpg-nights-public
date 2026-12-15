# RPG Nights

**RPG Nights** is club-night and organisation management for tabletop RPG groups: recurring evenings, venue tables, GM proposals, and player bookings.

This repository is a modified version of [Structura Ludis](https://github.com/lolautruche/StructuraLudis), licensed under AGPL-3.0 (see [License](#license)).

### Key pillars
- **Organisations & memberships:** Admin, GM, and member roles per club.
- **Club nights:** Recurring series, occurrences, room tables, waitlists, and booking conflict checks.
- **Game catalogue:** Categories and games (stored catalogue; no live GROG sync).
- **Accounts & trust:** Email verification, password reset, optional TOTP (account and super-admin MFA).
- **Staff extras:** GM credits, org media, Telegram and WhatsApp messaging (with a WhatsApp sidecar service).

---

## Technical Stack

### Backend
- Python 3.12, FastAPI, SQLAlchemy 2.0 (Async), Pydantic v2
- PostgreSQL 16 with Alembic migrations
- Clean Architecture / Domain-Driven Design (DDD)
- JWT authentication

### Frontend
- Next.js 16 (App Router), React 19
- TypeScript, Tailwind CSS
- next-intl for UI i18n (**nl** / **en**)
- Jest + Testing Library

Transactional email templates also support **en**, **nl**, and **fr** (backend).

### Infrastructure
- Docker Compose for **local development** (dev servers with bind-mounted source)
- Services: API, frontend, PostgreSQL, Mailpit, RabbitMQ, WhatsApp sidecar

---

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Make (optional, but recommended)

### Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/Woutarr/rpg-nights-public.git
cd rpg-nights-public

# 2. Copy environment file
cp .env.example .env

# 3. Start all services
make up

# 4. Run migrations and seed the database
make db-migrate
make db-seed
```

The application will be available at:
- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000 (proxied from the frontend at `/api/*`)
- **API Documentation:** http://localhost:8000/docs
- **Mailpit (dev email UI):** http://localhost:8025

---

## Make Commands

Run `make help` to see all available commands. Here are the most common ones:

### Docker
| Command | Description |
|---------|-------------|
| `make up` | Start all containers |
| `make down` | Stop all containers (preserves data) |
| `make restart` | Restart all containers |
| `make logs` | Follow all container logs |
| `make build` | Rebuild all containers |
| `make clean` | Stop and remove volumes (**deletes DB data**) |

### Database
| Command | Description |
|---------|-------------|
| `make db-migrate` | Run database migrations |
| `make db-seed` | Load fixtures (keeps existing data) |
| `make db-fixtures` | Reset DB and load fresh fixtures |
| `make db-reset` | Reset database (**deletes all data**) |
| `make db-shell` | Open psql shell |

### Development
| Command | Description |
|---------|-------------|
| `make backend-restart` | Restart backend container |
| `make backend-logs` | Follow backend logs |
| `make whatsapp-logs` | Follow WhatsApp sidecar logs |
| `make frontend-restart` | Restart frontend with clean cache |
| `make frontend-logs` | Follow frontend logs |
| `make test` | Run all tests |
| `make test-backend` | Run backend tests only |
| `make test-frontend` | Run frontend tests only |

---

## Development Fixtures

The seed script creates a complete dataset for development and testing. Password for all accounts: **`password123`**.

### Accounts

| Role | Email |
|------|-------|
| Super Admin | admin@structura-ludis.dev |
| Leiden org admin | orgadmin@leidenrpg.nl |
| Leiden GMs | gm1@example.com … gm7@example.com |
| Leiden players | player1@example.com … player21@example.com |
| Haagse Spelavond org admin | orgadmin@haagsespelavond.nl |
| Haagse GMs | gm1@haagsespelavond.nl … gm6@haagsespelavond.nl |
| Haagse players | player1@haagsespelavond.nl … player14@haagsespelavond.nl |

### Fixture data
- **Organisations:** Leiden RPG Nights (public), Haagse Spelavond
- Venues, series, sample nights, catalogue entries, and scenario tables on upcoming nights

See [backend/scripts/seed_db.py](backend/scripts/seed_db.py) for details.

### Fixture Commands

```bash
# Load fixtures (first time or to add new data)
make db-seed

# Reset DB and load fresh fixtures (interactive confirmation)
make db-fixtures

# Complete database reset without fixtures
make db-reset
```

---

## Running Tests

```bash
# Run all tests
make test

# Backend only
make test-backend

# Frontend only
make test-frontend
```

---

## Project Structure

```
rpg-nights/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routes
│   │   ├── core/             # Config, security, database, email
│   │   ├── domain/           # DDD entities (night, org, user, messaging, …)
│   │   └── infrastructure/   # External services
│   ├── scripts/              # CLI scripts (seed_db, etc.)
│   └── alembic/              # Database migrations
├── frontend/
│   ├── src/
│   │   ├── app/[locale]/     # Next.js pages with i18n
│   │   ├── components/
│   │   ├── lib/
│   │   └── contexts/
│   └── messages/             # en.json, nl.json
├── whatsapp/                 # WhatsApp sidecar (Baileys)
├── doc/
│   ├── guides/               # End-user guides per role
│   └── PRD.md
└── docker-compose.yml
```

---

## Documentation

- [User guides](doc/guides/README.md)
- [Roles and permissions](doc/roles-and-permissions.md)
- [Production database setup](doc/production-setup.md)
- [Email setup (production SMTP)](doc/email-setup.md)
- [Product Requirements Document (PRD)](doc/PRD.md)
- [Project Context](doc/PROJECT-CONTEXT.md)
- [Database Schema](backend/doc/database-schema.mmd) — Entity relationship diagram (Mermaid)
- [API Documentation](http://localhost:8000/docs) (when running)

---

## Production

`docker-compose.prod.yml` and `Caddyfile` contain no passwords. They read secrets from a `.env` file on the server (see `.env.example`). Do not commit `.env`.

```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Caddy serves `rpgnights.nl` and `www.rpgnights.nl` and reverse-proxies to the frontend. Postgres is not published on the host.

## License

This project is licensed under the **GNU Affero General Public License v3.0** (AGPL-3.0).

You are free to use, modify, and distribute this software. If you run a modified version on a server that users interact with, you must make the corresponding source available to them.

See [LICENSE](LICENSE) for details.