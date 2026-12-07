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