# Structura Ludis

**Structura Ludis** is club-night and organisation management for tabletop RPG groups: recurring evenings, venue tables, GM proposals, and player bookings.

### Key pillars
- **Organisations & memberships:** Admin, GM, and member roles per club.
- **Club nights:** Recurring series, occurrences, room tables, and waitlists.
- **Game catalogue:** Categories and games (manual catalogue; no live GROG sync).

---

## Technical Stack

### Backend
- Python 3.12, FastAPI, SQLAlchemy 2.0 (Async), Pydantic v2
- PostgreSQL 16 with Alembic migrations
- Clean Architecture / Domain-Driven Design (DDD)
- JWT authentication

### Frontend
- Next.js 14 (App Router)
- TypeScript, Tailwind CSS
- next-intl for i18n (FR/EN)
- Jest + Testing Library

### Infrastructure
- Fully Dockerized with multi-stage builds
- Docker Compose for local development

---

## Getting Started

### Prerequisites
- Docker & Docker Compose
- Make (optional, but recommended)

### Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/lolautruche/StructuraLudis.git
cd StructuraLudis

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
- **Backend API:** http://localhost:8000
- **API Documentation:** http://localhost:8000/docs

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
| `make frontend-restart` | Restart frontend with clean cache |
| `make frontend-logs` | Follow frontend logs |
| `make test` | Run all tests |
| `make test-backend` | Run backend tests only |
| `make test-frontend` | Run frontend tests only |

---

## Development Fixtures

The seed script creates a complete dataset for development and testing:

### Test Accounts (password: `password123`)

| Role | Email |
|------|-------|
| Super Admin | admin@structura-ludis.dev |
| Org admin | orgadmin@leidenrpg.nl |
| GM | gm1@example.com |
| Player | player1@example.com |

### Fixture data
- **Organisation:** Leiden RPG Nights (public)
- **Venue:** Grotius Centre with 4 room tables
- **Series:** Weekly Wednesday night + next occurrence
- **Game systems:** D&D 5e, Call of Cthulhu
- **Sample game** in the catalogue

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
StructuraLudis/
├── backend/
│   ├── app/
│   │   ├── api/              # FastAPI routes
│   │   ├── core/             # Config, security, database
│   │   ├── domain/           # DDD entities and business logic
│   │   └── infrastructure/   # External services
│   ├── scripts/              # CLI scripts (seed_db, etc.)
│   └── alembic/              # Database migrations
├── frontend/
│   ├── src/
│   │   ├── app/[locale]/     # Next.js pages with i18n
│   │   ├── components/       # React components
│   │   ├── lib/              # API client, utilities
│   │   └── contexts/         # React contexts (Auth, etc.)
│   └── messages/             # i18n translation files
├── doc/                      # Project documentation
│   └── PRD.md               # Product Requirements Document
└── docker-compose.yml
```

---

## Documentation

- [Product Requirements Document (PRD)](doc/PRD.md)
- [Project Context](doc/PROJECT-CONTEXT.md)
- [Session Workflow](backend/doc/session-workflow.md) - Session approval workflows and zone settings
- [Database Schema](backend/doc/database-schema.mmd) - Entity relationship diagram (Mermaid)
- [API Documentation](http://localhost:8000/docs) (when running)

---

## License

This project is licensed under the **GNU Affero General Public License v3.0** (AGPL-3.0).

This means you are free to use, modify, and distribute this software, but if you run a modified version on a server that users interact with, you must make the source code available to them.

See [LICENSE](LICENSE) for details.

