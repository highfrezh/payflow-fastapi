fintech-backend/
│
├── app/
│   ├── __init__.py
│   ├── main.py                        # FastAPI app factory, lifespan, global exception handlers
│   │
│   ├── core/                          # SHARED INFRASTRUCTURE (no business logic)
│   │   ├── __init__.py
│   │   ├── config.py                  # Settings via Pydantic BaseSettings (.env)
│   │   ├── database.py                # Engine, async session factory, get_db dependency
│   │   ├── security.py                # JWT creation/verification, password hashing, get_current_user
│   │   └── exceptions.py              # DomainError base class + global HTTP exception handlers
│   │
│   └── features/                      # VERTICAL SLICES (each is self-contained)
│       │
│       ├── __init__.py
│       │
│       ├── auth/                      # FEATURE: Authentication
│       │   ├── __init__.py
│       │   ├── router.py              # POST /auth/register, POST /auth/login
│       │   ├── schemas.py             # RegisterRequest, LoginRequest, TokenResponse
│       │   ├── service.py             # AuthService: hash password, verify, issue JWT
│       │   ├── repository.py          # UserRepository: find_by_email, create_user
│       │   └── models.py              # User ORM model (id, email, hashed_password, created_at)
│       │
│       ├── accounts/                  # FEATURE: Account management
│       │   ├── __init__.py
│       │   ├── router.py              # POST /accounts, GET /accounts/{id}, GET /accounts/{id}/balance
│       │   ├── schemas.py             # AccountCreate, AccountResponse, BalanceResponse
│       │   ├── service.py             # AccountService: create account, validate ownership, calc balance
│       │   ├── repository.py          # AccountRepository: get_by_id, create, get_by_user
│       │   └── models.py              # Account ORM model (id, user_id, account_number, currency, created_at)
│       │
│       ├── transfers/                 # FEATURE: Money movement (the core fintech slice)
│       │   ├── __init__.py
│       │   ├── router.py              # POST /transfers, POST /deposits, POST /withdrawals
│       │   ├── schemas.py             # TransferRequest, TransferResponse, DepositRequest, WithdrawRequest
│       │   ├── service.py             # TransferService: validate balance, orchestrate ledger entries,
│       │   │                          #   enforce idempotency, raise InsufficientFundsError
│       │   ├── repository.py          # LedgerRepository: create_entry, get_entries_for_account,
│       │   │                          #   check_idempotency_key, get_balance_from_entries
│       │   └── models.py              # Transaction ORM model (id, idempotency_key, status, created_at)
│       │                              # LedgerEntry ORM model (id, transaction_id, account_id,
│       │                              #   amount, entry_type, created_at)
│       │
│       └── users/                     # FEATURE: User profile (optional, but clean)
│           ├── __init__.py
│           ├── router.py              # GET /users/me, PATCH /users/me
│           ├── schemas.py             # UserResponse, UserUpdate
│           ├── service.py             # UserService: get profile, update profile
│           ├── repository.py          # UserRepository: get_by_id, update
│           └── models.py              # (imports from auth/models.py — User is shared)
│
├── alembic/                           # Database migrations
│   ├── versions/
│   │   └── 001_initial.py             # Creates users, accounts, transactions, ledger_entries tables
│   └── env.py
│
├── tests/                             # TESTS (mirror the feature structure)
│   ├── __init__.py
│   ├── conftest.py                    # Fixtures: test DB, async client, seeded users/accounts
│   │
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── test_router.py             # Integration: register → login → get token
│   │   └── test_service.py            # Unit: password hashing, JWT issuance
│   │
│   ├── accounts/
│   │   ├── __init__.py
│   │   ├── test_router.py             # Integration: create account, get balance
│   │   └── test_service.py            # Unit: balance calculation from ledger entries
│   │
│   └── transfers/
│       ├── __init__.py
│       ├── test_router.py             # Integration: transfer → check balances → retry with same key
│       └── test_service.py            # Unit: insufficient funds, idempotency, double-entry validation
│
├── .env                               # Local secrets (never committed)
├── .env.example                       # Template for environment variables
├── .gitignore
├── alembic.ini
├── pyproject.toml                     # Dependencies (fastapi, sqlalchemy, alembic, pytest, etc.)
└── README.md



With your folder structure ready and PostgreSQL chosen, the best way to start is to build **one vertical slice at a time**, beginning with the foundation that everything else depends on. The order is important because each slice relies on the one before it, and this approach keeps you from getting stuck in a layer-by-layer build that never produces a working feature.

Here is the step-by-step order to build, with concrete details for PostgreSQL integration at each stage.

---

### 🧱 Step 1: Build `core/` — The Shared Foundation

Before you write a single route, you need the infrastructure that every feature will use. This is not a vertical slice; it is the platform the slices run on. The goal of this step is to have a **working database connection** and a **test session fixture** that proves you can talk to PostgreSQL.

**What to build:**
- **`core/config.py`**: A `Settings` class using `pydantic-settings` that reads your PostgreSQL connection string from `.env`. The database URL should use the `postgresql+asyncpg://` scheme, because you are building an async application.
- **`core/database.py`**: Create the async engine and session factory. Use `create_async_engine` with connection pooling settings that include `pool_pre_ping=True` for liveness checks. The `get_db` dependency should yield a session, commit on success, and roll back on exception—this dependency owns the transaction lifecycle, and your repositories should only call `flush()`, never `commit()`. Set `expire_on_commit=False` on the session factory; with the default `True`, accessing an object after commit triggers a lazy load that fails in async code.
- **`core/exceptions.py`**: Define a base `DomainError` class and the global exception handlers that convert domain errors into HTTP responses. This keeps `HTTPException` out of your service and repository layers.

**PostgreSQL-specific detail:** Your `DATABASE_URL` in `.env` will look like `postgresql+asyncpg://user:password@localhost:5432/fintech_db`. Install the dependencies `sqlalchemy[asyncio]` and `asyncpg` alongside FastAPI.

**Milestone:** You should be able to start a Python shell, import `get_db`, and execute a trivial `SELECT 1` against PostgreSQL. If that works, your foundation is solid.

---

### 🔐 Step 2: Build `features/auth/` — The First Vertical Slice

Auth is the first slice because every other feature needs to know who the user is. Building it end-to-end through all five layers—router, schema, service, repository, model—will prove that your architecture works and give you a template for every feature that follows.

**What to build:**
- **`models.py`**: A `User` ORM model with `id` (UUID), `email` (unique), `hashed_password`, and timestamps. Use SQLAlchemy 2.0 typed syntax: `Mapped[UUID]` for the ID and `Mapped[str]` for non-nullable fields. Add a `TimestampMixin` with `server_default=func.now()` so the database, not the ORM, generates timestamps—this is more resilient.
- **`schemas.py`**: `RegisterRequest` (email, password), `LoginRequest`, and `TokenResponse`. Validate that the email is a valid format and the password meets a minimum length.
- **`repository.py`**: `UserRepository` with `get_by_email` and `create_user`. The repository receives an `AsyncSession` and uses `session.flush()` after adding a user, not `commit()`.
- **`service.py`**: `AuthService` with `register` (hash the password, check for duplicates, create the user) and `login` (verify the password, issue a JWT). Use `passlib` or `bcrypt` for hashing and `python-jose` or `PyJWT` for tokens.
- **`router.py`**: `POST /auth/register` and `POST /auth/login`. The routes should be thin: validate with schemas, call the service, return the response.

**PostgreSQL-specific detail:** Run your first Alembic migration. Initialize Alembic with `alembic init alembic`, configure `env.py` to import your `Base` and all models, and generate an initial migration with `alembic revision --autogenerate -m "create users table"`. Apply it with `alembic upgrade head`. This is the moment your `User` model becomes a real PostgreSQL table.

**Milestone:** You can register a user via `POST /auth/register`, log in via `POST /auth/login`, and receive a JWT. The user exists in PostgreSQL. You can verify this with a `psql` query.

---

### 🏦 Step 3: Build `features/accounts/` — The Second Slice

Accounts depend on auth: an account belongs to a user. This slice introduces a relationship between features—the `Account` model has a foreign key to `users.id`—and it teaches you how to scope data access to the authenticated user.

**What to build:**
- **`models.py`**: An `Account` ORM model with `id` (UUID), `user_id` (foreign key to `users.id`), `account_number` (unique), `currency`, and timestamps. Do not add a mutable `balance` column yet—balances will be derived from ledger entries in the next step.
- **`repository.py`**: `AccountRepository` with `create`, `get_by_id`, and `get_by_user`. Every query that fetches an account for a user should include `WHERE user_id = :user_id` to enforce ownership.
- **`service.py`**: `AccountService` with `create_account` (generate a unique account number, associate it with the current user) and `get_account` (raise `AccountNotFoundError` if the account does not belong to the user).
- **`router.py`**: `POST /accounts` (create) and `GET /accounts/{account_id}` (retrieve). Use a `get_current_user` dependency from `core/security.py` to authenticate the request.

**PostgreSQL-specific detail:** Generate a new Alembic migration for the `accounts` table. Because `Account` has a foreign key, Alembic will include the constraint in the migration. Apply it and verify the relationship in PostgreSQL.

**Milestone:** An authenticated user can create an account and retrieve it. A second user cannot retrieve the first user's account.

---

### 💸 Step 4: Build `features/transfers/` — The Core Fintech Slice

This is the heaviest and most important slice. It introduces the **double-entry ledger**, **idempotency**, and **atomic money movement**—the concepts that separate a fintech backend from a generic CRUD app.

**What to build:**
- **`models.py`**: Two models.
    - **`Transaction`**: `id` (UUID), `idempotency_key` (unique, not null), `status` (enum: pending/completed/failed), timestamps. The unique constraint on `idempotency_key` is your first line of defense against duplicate processing.
    - **`LedgerEntry`**: `id` (UUID), `transaction_id` (foreign key), `account_id` (foreign key), `amount` (use `NUMERIC(18, 4)` or `DECIMAL`—**never `FLOAT`**, because floating-point math loses precision with money), `direction` (enum: debit/credit), and `created_at`. This table is **append-only**: entries are never updated or deleted; corrections are new reversing entries.
- **`repository.py`**: `LedgerRepository` with `check_idempotency_key`, `create_entry`, `get_entries_for_account`, and `get_balance_from_entries` (a `SUM` query that calculates the balance by summing credits and subtracting debits).
- **`service.py`**: `TransferService.execute_transfer`. The logic:
    1. Check if the `idempotency_key` already exists. If it does, return the cached response instead of processing again.
    2. Fetch the source account and verify sufficient funds. **In a production system you would lock the account row with `FOR UPDATE` to prevent race conditions**, but for a practice project, you can start without locking and add it later as a learning step.
    3. Create a `Transaction` record.
    4. Create **two `LedgerEntry` records**: a debit from the source account and a credit to the destination account, for the same amount. This is the double-entry invariant: the sum of all entries is always zero.
    5. Return a `TransferResponse` with the transaction ID and new balance.
- **`router.py`**: `POST /transfers`. Require an `Idempotency-Key` header (or a field in the request body). The route should be thin: validate the schema, call the service, return the response.

**PostgreSQL-specific detail:** Generate and apply an Alembic migration for both `transactions` and `ledger_entries`. The unique index on `idempotency_key` is critical. Consider adding an index on `ledger_entries.account_id` for balance queries.

**Milestone:** A user can transfer money to another account. The `ledger_entries` table contains exactly two rows for the transaction (one debit, one credit). Retrying the same request with the same idempotency key returns the original response without creating new entries. The balance calculated from the ledger matches expectations.

---

### ✅ Step 5: Add Integration Tests (Alongside Each Slice)

Do not wait until the end to write tests. The vertical slice structure is designed for testing, and each slice should ship with its own tests. The most important test is `tests/transfers/test_service.py`, where you mock the repositories and verify that:
- A transfer with insufficient funds raises `InsufficientFundsError`.
- A duplicate idempotency key returns the cached response.
- Every transfer creates exactly one debit and one credit entry.

For integration tests against PostgreSQL, override the `get_db` dependency with a test session that uses a separate test database. A common pattern is to create the schema once per session, then wrap each test in a transaction that is rolled back at teardown, so tests do not pollute each other.

---

### 🗺️ The Build Order at a Glance

| Order | What to Build | Why It Comes Here | Working Milestone |
| :--- | :--- | :--- | :--- |
| **1** | `core/` (config, database, exceptions) | Everything depends on it | You can query PostgreSQL |
| **2** | `features/auth/` | Every other feature needs users | Register → login → JWT works |
| **3** | `features/accounts/` | Accounts belong to users | Create and retrieve an account |
| **4** | `features/transfers/` | Money movement depends on accounts | A transfer creates two ledger entries |
| **5** | Tests (alongside each slice) | Proves the slice works in isolation | `pytest` passes for each feature |

Start with **Step 1**. Do not move to `auth/` until you have a working `get_db` dependency and can execute a trivial query against PostgreSQL. That single foundation is what everything else—the ledger, the idempotency checks, the balance calculations—will rest on. Once that is solid, each subsequent slice becomes a focused, testable unit of work, and you will have a working fintech backend feature by feature rather than layer by layer.