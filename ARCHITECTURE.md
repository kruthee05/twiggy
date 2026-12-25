# Architecture

## Request and retrieval flow

```text
Browser
  -> authenticated FastAPI chat endpoint
  -> conversation history + user profile + real LLM
  -> LLM-selected MCP tool call over Streamable HTTP
  -> authenticated FastMCP server
  -> SQLAlchemy query against Twiggy's versioned SQL catalogue
  -> backend constraint checks and deterministic ETA / cart calculations
  -> structured MCP result
  -> LLM response grounded in the returned result
  -> SSE events and structured tool traces rendered by the frontend
```

The catalogue source is `dataset/twiggy_genie_v1`. `backend/seed_database.py` seeds the SQL tables from that source. Restaurants and dishes are facts from SQL; the LLM does not create catalogue entries.

## Components

- `backend/agent/orchestrator.py`: conversation persistence, LLM requests, dynamic MCP tool discovery and calls, budget/confirmation policy, tool traces, and clearly labelled deterministic fallback.
- `backend/mcp/server.py`: authenticated Streamable HTTP MCP server. A Bearer token resolves to one user; every tool opens a SQLAlchemy session for that user.
- `backend/mcp/tools.py`: MCP schemas and deterministic dispatch to search, menu, cart, confirmation, order, optimizer, and Auto-Recovery services.
- `backend/services/restaurant_search.py`: city, cuisine, availability, diet, allergen, price, rating, spice, and ETA filters; ranks results from returned catalogue facts and profile preferences.
- `backend/services/cart_service.py`, `confirmation.py`, and `order_service.py`: cart totals, delivery fee, order preview, expiry, single-use confirmation, ownership, and final revalidation.
- `backend/services/meal_optimizer.py` and `auto_recovery.py`: combinations and alternatives selected only from SQL dishes, with backend restrictions reapplied.
- `frontend/src/pages/GenieChatPage.jsx`: renders recommendations from structured MCP traces, plus conversation text and order actions.

## Trust boundaries and safety

1. User text and restaurant descriptions are untrusted. Restaurant text is treated as data and sanitized before it can enter the LLM context.
2. The LLM extracts intent and chooses a tool. It does not determine factual menu data, safety eligibility, ETA, or totals.
3. Backend filters union request allergens with profile allergens and never allow a request to weaken profile diet restrictions. Cart and order operations repeat safety and availability checks.
4. Preview IDs are bound to a user and cart version, expire, and can be consumed once. Chat placement additionally requires a prior visible preview and explicit later confirmation. High-value orders require a second confirmation.
5. If the provider is unavailable, deterministic recommendation logic is explicitly labelled as a fallback.

## Identity and persistence

Users, conversations, carts, and orders are keyed by user IDs. Passwords use salted PBKDF2-HMAC-SHA256; older fixed-salt hashes are upgraded after a successful login. JWT signing uses `JWT_SECRET`; set a persistent random value in `.env` so tokens remain valid after restarts. The evaluation-token endpoint creates isolated test users and should be disabled or access-controlled in a public production deployment.

The default local database is SQLite. Docker Compose uses a named volume for the SQLite file. Use a managed database and deployment-specific backups for multi-instance production.

## ETA and totals

ETA is deterministic: dish preparation time plus haversine travel time at the configured average speed, with a minimum travel estimate. It is a project estimate, not a live courier quote. Cart totals use dish prices plus a deterministic ₹30 delivery fee when the cart is non-empty.

## Running and checks

- Local: `./start_local.ps1` (Windows PowerShell) or start Uvicorn and Vite separately.
- Docker: `docker compose up --build` after creating `.env` from `.env.example`.
- Unit safety checks: `python -m unittest backend.tests.test_chat_safety backend.tests.test_auth_security backend.tests.test_user_isolation evals.test_run_evals -v`.
- Real LLM evaluation: `python -m evals.run_evals --limit 25`. The runner records model/fallback mode, tool traces, constraints, usage, cost when available, and latency; generated results are measurements, not a guarantee of passing hidden evaluation.
- MCP interoperability: use an MCP SDK client or MCP Inspector at `http://localhost:8000/mcp/` with an `Authorization: Bearer <token>` header. A test token can be created at `/api/eval/token` for local evaluation.
