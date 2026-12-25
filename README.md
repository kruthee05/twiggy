# Twiggy Genie+ — Foodverse

Twiggy Genie+ is a catalogue-grounded food concierge. A real LLM interprets requests and selects MCP tools; the backend retrieves all menu facts from the official Twiggy SQL catalogue and enforces diet, allergen, availability, price, ETA, and order-confirmation rules.

Read [ARCHITECTURE.md](ARCHITECTURE.md) for the request flow, trust boundaries, data model, and deployment notes.

## Local setup

1. Install Python dependencies:

   ```powershell
   python -m pip install -r backend\requirements.txt
   ```

2. Create and configure `.env`:

   ```powershell
   Copy-Item .env.example .env
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```

   Put the generated value in `JWT_SECRET` and configure `LLM_API_KEY`. Keep `.env` private. `AGENT_MODE=llm` is the default intended mode; local fallback is clearly labelled if the provider is unavailable.
   `LLM_MAX_TOKENS` caps completion size so providers do not price or reject a request as if it could emit 65,536 tokens.

3. Start both services from PowerShell:

   ```powershell
   .\start_local.ps1
   ```

   - Frontend: `http://localhost:5173`
   - Backend: `http://localhost:8000`
   - Health: `http://localhost:8000/health`

## Docker

After configuring `.env`, run:

```powershell
docker compose up --build
```

The frontend is built as static assets and served on port 5173. The backend uses `backend/requirements.txt`; SQLite persists in the `twiggy_data` volume. Set `VITE_API_URL` to the browser-reachable API origin when deploying remotely.

## MCP

The authenticated Streamable HTTP MCP endpoint is `http://localhost:8000/mcp/`. It exposes search, menu, cart, order preview/placement, tracking/cancellation, meal optimization, and Auto-Recovery tools. Use an MCP SDK client or MCP Inspector with a Bearer token in the `Authorization` header.

For local evaluation, `POST /api/eval/token` creates an isolated profile and returns a token. Do not expose this evaluation-token endpoint publicly without adding access controls.

## Tests and evaluations

Run the deterministic backend checks:

```powershell
python -m unittest backend.tests.test_chat_safety backend.tests.test_auth_security backend.tests.test_user_isolation evals.test_run_evals -v
```

Run at least 25 official intents against the configured live LLM and local backend:

```powershell
python -m evals.run_evals --limit 25
```

The runner writes JSON and CSV with per-intent outcomes, tool calls, model/fallback mode, constraint violations, latency, token usage, and provider cost when available. Keep the generated artifacts with the exact code revision and environment used; do not describe a fallback run as a real-LLM result.

## Official data

Fresh seeds use `dataset/twiggy_genie_v1`: 120 restaurants and 3,000 dishes. Restaurant and dish names, prices, ratings, allergens, classifications, and preparation times come from this dataset in SQL.
