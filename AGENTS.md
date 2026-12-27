# English Trainer MVP — Codex working agreement

Repository: kalentivan/eng_bot. Goal: deliver a demo-ready Telegram Mini App / standalone web UI for English learning, with a single modular FastAPI backend and PostgreSQL. Russian-first interface, original 16-lesson course, a vocabulary mnemonic feature, and phrase trainer. Start with buttons. Add voice incrementally.

## Non-negotiable architecture
- Separate root projects: `backend/`, `frontend/`, `bot/`, `content/`, `infra/` if needed; root `compose.yaml`, `.env.example`, `README.md`.
- One backend process and one database; bot may be a separate Python process importing the same backend application services through a shared Python package. **No second HTTP backend** and no direct DB access from the frontend.
- FastAPI, Pydantic v2, PostgreSQL, Alembic, uv, Python version selected based on dependency compatibility. Use the existing extended internal MetaORM from ABIE, not the PyPI namesake. Locate the actual source and revision, reuse its models/repositories/session conventions, and port only necessary code and tests. Do not silently substitute another ORM. If source access is unavailable, report the blocker. This repository is public: do not publish private ABIE code without explicit authorization; use a private dependency or make the target private before copying.
- Modules: `app/core`, `app/auth`, `app/users`, `app/courses`, `app/lessons`, `app/vocabulary`, `app/associations`, `app/exercises`, `app/training`, `app/progress`, `app/integrations`. Each domain owns models, schemas, repository, service, router as needed. Keep business logic out of routers.
- Vue 3 + TypeScript + Vite + Pinia + Vue Router recommended (React only with ADR rationale); accessible mobile-first UI. Isolate Telegram SDK in `frontend/src/platform/`. API client generated from OpenAPI when practical.
- Runtime auth: Telegram initData validated server-side (HMAC/signature + auth_date freshness); issue application session/JWT with independent internal user UUID. Development login only behind explicit DEV_AUTH, disabled in production. No trust in frontend-provided telegram user IDs.
- Original lesson content only; do not copy paid or proprietary video, transcript, or pedagogical tables verbatim. Seed content is independently written and linguistically reviewed before claiming ready.
- AI keys stay server-side. Introduce provider interfaces, mock/fake adapters for tests, retries and timeouts, user rate limits, bounded costs. SVG must be sanitized and never execute script, event handlers, external references, foreignObject or unsafe markup. Image generation should degrade gracefully.
- Persistence: user-specific associations and progress keyed by internal user ID; training attempts append-only and idempotent where requests can retry. Enforce data access ownership.
- No Kubernetes, NATS, Redis, microservices, sophisticated infrastructure, payment systems, classrooms, leaderboard, etc. in MVP.

## Scope / phased delivery
1. Click-first core: launch Telegram bot, login, 16 lesson placeholders/outline with one fully populated lesson, theory blocks (text/table/diagram), exercises, vocabulary, per-user associations and progress, Docker Compose, tests. It must work without API keys.
2. AI mnemonic suggestions (regenerate), selected association, image via safe SVG or provider; caching; proper user quotas.
3. Audio playback and speech input, phrase response checking and history.
4. Voice commands/navigation once prior phases have been validated.

## Parallel work rules
- **Agent 0** must complete structure, ADR, schema/API contracts, scaffold and minimal CI before independent agents start.
- Agents work in separate branches or worktrees: `feat/backend-learning`, `feat/frontend`, `feat/ai-mnemonics`, `feat/content`, `feat/voice`. No shared-branch concurrent edits.
- Domain ownership: backend-learning owns backend domain modules/migrations; frontend owns frontend; ai-mnemonics owns backend/app/associations + integrations/ai only after coordination; content owns content; voice owns frontend/src/features/voice and backend/app/integrations/speech and backend/app/training voice endpoints; coordinate overlapping files via PRs.
- Agent 0 defines `docs/openapi-contract.md`, `docs/data-model.md`, `docs/decisions/0001-architecture.md` before parallel work. API-breaking changes require coordination.
- Every agent must finish with runnable checks, changed files, limitations, and a PR. Never claim done without actual tests.
- Integrator reviews/merges sequentially; handles migrations conflicts, CORS, environment, bot launch, smoke test and mobile Telegram WebView.
- Use small pull requests; no secrets, tokens, generated binary files, or .env in git.

## Definition of demo-ready
`docker compose up --build` starts PostgreSQL/API/frontend/bot (bot optional if token absent); fresh database migrates/seeds; one complete lesson usable; vocabulary association persists on refresh; exercises save attempts/progress; mobile UI works; tests pass; README and setup are accurate.
