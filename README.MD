# PayFlow — Distributed Wallet & Payment Processing Engine

A pan-African payments backend built with **FastAPI**, **PostgreSQL**, **Redis**, and **Docker**.
PayFlow issues country-scoped account numbers, moves money through an append-only
double-entry ledger, and runs as stateless API instances behind a load balancer with
shared state in PostgreSQL and Redis.

---

## System Architecture (HLD)

![PayFlow High-Level Design](docs/payflow-hld.png)

*High-level design: stateless application tier behind a load balancer, PostgreSQL as the
source of truth for the ledger, Redis for rate-limit counters and cache-aside, and a
transactional outbox feeding asynchronous notification workers. Components shown beyond
the current scope (broker, read replica, sharding, metrics pipeline) are listed under
[Future work](#future-work) and are **not** implemented.*

### What is implemented (solid arrows in the HLD)

- nginx round-robin → two stateless FastAPI instances (`X-Instance-ID` header proves routing)
- JWT auth (access + refresh, rotation) — no server-side session state
- PostgreSQL primary: accounts, append-only `ledger_entries`, `transactions`, `countries`
- Redis: distributed rate-limit counters + cache-aside for account reads
- Transactional outbox table + background worker (polls `outbox_events`)
- Global exception handling with a single JSON error envelope
- 13 unit tests (`pytest -v`)

Components on the HLD that are **not** implemented yet: message broker, PostgreSQL read
replica, sharding, out-of-band metrics pipeline — see [Future work](#future-work).

---

## Highlights

- **Concurrency-safe double-entry ledger** — every money movement writes one `Transaction`
  and exactly two append-only `LedgerEntry` rows (DEBIT + CREDIT) with `Numeric(18,4)`
  amounts; balances are updated under `SELECT … FOR UPDATE` row locks acquired in
  deterministic UUID order to prevent deadlocks. Verified invariant:
  `SUM(credits) − SUM(debits) = 0.0000` across deposits and transfers.
- **Deterministic, collision-free account numbers** — `{ISO 3166-1 numeric country code}{7-digit PostgreSQL sequence}`
  (e.g. Nigeria → `566…`), backed by a seeded `countries` table covering all 54 African
  countries. No random generation, no retry loops.
- **End-to-end idempotency** — client-supplied `Idempotency-Key` on transfers and deposits,
  persisted under a `UNIQUE` database constraint. A replayed request returns the original
  transaction without double-debiting, including under concurrent duplicate requests.
- **Transactional Outbox pattern** — domain events (`transfer.completed`) are written inside
  the same database transaction as the ledger movement; an independent worker polls
  `outbox_events`, delivers, and stamps `processed_at`. No dual-write inconsistency, no
  lost events on crash between commit and delivery.
- **Redis-backed distributed rate limiting** — atomic Lua fixed-window (`INCR` + `EXPIRE`),
  per-IP and per-user scopes, fail-open on Redis outage. Verified: the 6th login attempt
  against a 5/min limit returns `429 RATE_LIMIT_EXCEEDED` with `retry_after_seconds`,
  before the endpoint body (and its database lookup) runs.
- **Cache-aside on account reads** — Redis, 60s TTL, write-path invalidation on every
  balance-changing operation, fail-open to PostgreSQL on cache outage.
- **Horizontal scalability demonstrated** — two stateless Uvicorn instances behind nginx
  round-robin; JWT auth, rate-limit counters, ledger reads, and idempotent replays behave
  identically regardless of which instance serves the request.
- **13 unit tests in ~0.5s** with no external services (repositories, session, and Redis
  mocked), locking in transfer rules, deposit rules, rate-limit behavior, and cache
  invalidation.

---

## Architecture

### Layering (per feature slice)

```
router → schemas (Pydantic) → service (business rules) → repository → ORM model → database
```

- **Routers** are thin — validate input, delegate, return the schema. No business logic.
- **Services** own all business rules and raise typed `DomainError` exceptions.
- **Repositories** are the only layer that executes SQL; they return `None` for missing rows
  and never raise domain exceptions.
- **ORM models** never leak past the repository; **Pydantic schemas** never reach the repository.

### Project layout (vertical slices)

```
app/
├── main.py                  # app factory, lifespan, exception handler registration
├── core/                    # shared infrastructure
│   ├── config.py            # Pydantic Settings
│   ├── database.py          # async engine, session factory, get_db
│   ├── redis.py             # shared async Redis client
│   ├── cache.py             # cache-aside helpers (fail-open)
│   ├── security.py          # bcrypt hashing, JWT issue/decode
│   ├── rate_limit.py        # Redis Lua fixed-window limiter (IP + user scopes)
│   ├── models.py            # Country lookup model
│   ├── exceptions.py        # DomainError hierarchy (shared)
│   └── handlers.py          # global exception handlers
└── features/
    ├── auth/                # users, roles, register/login/refresh, get_current_user
    ├── accounts/            # accounts, deposits (clearing-account double-entry)
    ├── transfers/           # transactions, ledger entries, history read model
    └── notifications/       # outbox_events model, repository, background worker
```

### Core design decisions

**Double-entry ledger, not a balance column alone.** `accounts.balance` is a materialized
cache of the ledger; correctness is defined by the invariant `SUM(credits) − SUM(debits) = 0`.
Corrections would be reversing entries, never edits.

**The clearing account.** Deposits are not money creation — they debit a system-owned
clearing account (`is_system = true`, account `0000000000`) and credit the user's account
in the same transaction. The ledger invariant holds from the very first deposit.

**Idempotency at the database, not in the application.** The `UNIQUE` constraint on
`transactions.idempotency_key` is the real arbiter under concurrency; the application-level
lookup is an optimization.

**Locks in deterministic order.** A transfer locks both account rows with
`SELECT … FOR UPDATE` ordered by primary-key UUID — concurrent opposite transfers
(A→B and B→A) acquire locks in the same order and cannot deadlock.

**One account per user, one currency (UAD).** Deliberate scope reduction: with a single
unified currency the transfer API derives the source account from the authenticated user.
The account's country prefix is fixed at creation; the user's KYC country is a separate
mutable field.

**Transactional outbox instead of in-request side effects.** `transfer.completed` is
written inside the transfer transaction. A separate polling worker delivers and marks it.
A crash between commit and delivery loses no event; a rolled-back transfer leaves no orphan
event.

**Shared state, stateless instances.** Sessions are JWT (no server state), rate-limit
counters and caches live in Redis, all durable data in PostgreSQL.

**Fail-open for protective layers.** The rate limiter and cache degrade to normal operation
when Redis is unavailable (logged). The ledger fails closed — no database means no money
operations.

---

## API surface

| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| POST | `/api/v1/auth/register` | — | 3/min per IP |
| POST | `/api/v1/auth/login` | — | 5/min per IP; access + refresh tokens |
| POST | `/api/v1/auth/refresh` | refresh token | token rotation; access tokens rejected here |
| GET | `/api/v1/auth/me` | Bearer | full profile |
| POST | `/api/v1/accounts/` | Bearer | one account per user; `country` required |
| GET | `/api/v1/accounts/` | Bearer | cached 60s, invalidated on every write path |
| GET | `/api/v1/accounts/{account_id}` | Bearer | ownership enforced |
| POST | `/api/v1/accounts/deposit` | Bearer | 10/min per user; idempotent; clearing-account double-entry |
| POST | `/api/v1/transfers/` | Bearer | 10/min per user; idempotent; row-locked double-entry |
| GET | `/api/v1/transfers/` | Bearer | paginated history (read model over the ledger) |
| GET | `/api/v1/transfers/{transaction_id}` | Bearer | transaction detail, owner-scoped |

All errors share one envelope:

```json
{ "error": { "code": "...", "message": "...", "retryable": false, "details": {} } }
```

---

## Running locally

**Prerequisites:** Python 3.12+, PostgreSQL, Docker (for Redis and nginx).

```bash
python -m venv venv
# Windows: venv\Scripts\activate
source venv/bin/activate
pip install -r requirements.txt
```

Create `.env` (see `.env.example`):

```env
DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/payflow
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=<random-64-hex>
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7
```

Start dependencies and apply migrations:

```bash
docker run -d --name payflow-redis -p 6379:6379 redis:7-alpine
alembic upgrade head
uvicorn app.main:app --reload
```

Interactive docs: `http://127.0.0.1:8000/docs`

### Background worker

```bash
python -m app.features.notifications.worker
```

### Horizontal-scaling demo (nginx + 2 instances)

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
uvicorn app.main:app --host 0.0.0.0 --port 8001
docker run -d --name payflow-nginx -p 8080:80 \
  -v "$(pwd)/nginx.conf:/etc/nginx/nginx.conf:ro" nginx:alpine
```

Responses include `X-Instance-ID` (serving process PID). Requests to
`http://localhost:8080` alternate between instances.

---

## Testing

```bash
pytest -v
```

13 unit tests, no external services required (repositories, session, and Redis mocked):

- `test_transfer_service.py` — insufficient funds (no commit), self-transfer, currency
  mismatch, successful transfer (both balances, 2 ledger entries, outbox write, single
  commit), idempotent replay (no lock, no commit, original transaction returned)
- `test_deposit_service.py` — clearing-account double-entry, idempotent replay, missing
  user account, missing clearing account
- `test_rate_limit.py` — under limit allowed, over limit → `429` with
  `retry_after_seconds`, Redis failure fails open
- `test_cache_invalidation.py` — deposit deletes the accounts cache key

---

## Future work

> The following are design targets visible on the HLD diagram but **not implemented** in
> this repository.

- **PostgreSQL read replica routing** — send "eligible reads" to a replica and handle
  replication lag (sticky reads / synchronous commit on payment writes).
- **Message broker for the outbox publisher** — publish committed outbox events to
  Redis/RabbitMQ so delivery scales past a single polling worker (at-least-once with
  idempotent consumers).
- **Sharding** — not warranted at current scale; would need account-id shard keys and a
  strategy for cross-shard transfers.
- **Sliding-window / token-bucket rate limiting** — the current limiter is fixed-window
  (known boundary burst).
- **Out-of-band metrics and latency SLOs** — metrics/logging pipeline plus load test with
  p95/p99 budgets.
- **Cursor pagination** for transaction history (offset pagination can shift rows under
  concurrent writes).
- **Refresh-token revocation store** and integration tests against real PostgreSQL.

---

## Known limitations

- Rate limiter identifies clients by `request.client.host`; behind nginx this is the proxy
  IP unless `--proxy-headers` / `X-Forwarded-For` trust is configured.
- Account number sequence capped at 7 digits (`MAXVALUE 9999999`).
- Offset pagination only.
- Unit-level tests; no database integration suite yet.