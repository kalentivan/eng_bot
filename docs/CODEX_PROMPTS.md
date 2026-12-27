# Codex multi-agent execution plan

Read `AGENTS.md` before starting. Do NOT launch parallel agents until Agent 0 has delivered a working scaffold and frozen interfaces. Use Git branches/worktrees or independent Codex tasks; agents must not edit the same checkout simultaneously.

## Agent 0 — Architect / scaffold (run first, sequentially)
You are the principal software architect and bootstrap engineer. Implement a usable scaffold in this repository, not just a theoretical plan.
1. Inspect repo and AGENTS.md. Define original English Trainer MVP, both Telegram Mini App and standalone Web/PWA.
2. Select simple modular-monolith FastAPI architecture, `backend/app`, `frontend`, `bot`, `content`, `compose.yaml`. One API backend, separate Aiogram bot process importing shared services; do NOT create a second backend. Locate the extended internal MetaORM in ABIE (not PyPI), inspect its actual implementation and tests, pin the source revision, reuse its repository/model/session conventions and validate migrations. Do not substitute another ORM without approval. Target repo is public; do not copy private ABIE source into it without explicit authorization. If access is blocked, report it. Avoid architecture astronomy and repositories with no purpose.
3. Create `docs/decisions/0001-architecture.md`, `docs/data-model.md`, `docs/openapi-contract.md`, `docs/content-format.md`, include schema for lessons/blocks, words, personal associations, exercises and attempts, training sessions, AI generation, voice eventuality. Define IDs UUID and ownership constraints.
4. Implement project skeleton, pinned dependency manifests / lock files where possible; minimal FastAPI lifespan/configuration, health endpoint, dev .env example, tests, Docker Compose API/Postgres/frontend/bot (bot optional when token absent), lint/test commands, CI. Prefer Vue 3 + TS + Vite. Add simple initial API and mobile app shell.
5. Auth: Telegram initData backend validation with age and HMAC; explicit DEV_AUTH local mode; independent user UUID. No secrets in repo. Deployable frontend even outside Telegram.
6. Make `docker compose up --build` runnable and show actual command outputs if execution possible.
7. Commit changes on `feat/architecture`; open PR against main. Clearly list where agents may safely write.
Acceptance: architecture docs exist, API runs and /health works, frontend builds, migration mechanism works, smoke tests pass. Do not start further agents until contracts are fixed.

## Agent 1 — Backend learning domain (after Agent 0)
Work in your own `feat/backend-learning` branch/worktree rebased from integrated Agent 0.
Own `backend/app/courses`, `lessons`, `vocabulary`, `exercises`, `training`, `progress` and corresponding migrations. Follow frozen docs/openapi-contract.md; changes only after coordination. Models, repositories, services, Pydantic schemas, routers. JSON lesson blocks: theory, table, simple diagram, example, quiz, vocabulary, voice-training placeholder. Lessons list/details; word list/detail; exercise answer checking (store accepted answers, avoid checking only client-side); append-only attempts; per-user progress; pagination and authorization. Tests for ownership, transactions and correctness; sample seed ingestion. Never touch frontend or AI integrations. Open PR.

## Agent 2 — Frontend application (after Agent 0)
Work in separate `feat/frontend` branch/worktree. Own only `frontend/`. Implement beautiful clear mobile-first Telegram Mini App and browser UI with Vue 3 + TypeScript. Screens Home, 16 Lessons, Lesson blocks (theory, tables, diagrams, exercises), Vocabulary word cards and personal association editing, Training screen with buttons, Progress. Loading/empty/error states, keyboard accessibility, theme adaptation, refresh persistence. Real API calls matching contract; mocks only for standalone local preview and clearly marked. Isolate Telegram code and use auth adapter. Do not implement speech yet. Build/tests and screenshots or manual smoke instructions. Open PR.

## Agent 3 — Content (after Agent 0)
Work in separate `feat/content` branch/worktree. Own `content/` and `docs/curriculum.md`. Produce complete original outline for 16 lessons, only first 1–2 lessons fully authored (clear tables, examples, grammar notes and verified answer variants), 100–150 curated common words, 30–50 initial practice phrases, 15–25 exercises. Ensure linguistic correctness and distinguish tense/aspect rather than oversimplify. Output validated JSON per docs/content-format.md; repeatable seed process is integrated via agreed import contract without editing other agents' files. No copied lectures or branded course text. Include a validation script in content/ if needed. Open PR.

## Agent 4 — Mnemonics / AI (after Agent 0; coordinate with backend agent)
Own `backend/app/associations` and `backend/app/integrations/ai`; agree migration owner with Agent 1 before changes (prefer Agent 1 owns migration). Implement personal editable association, list history of AI suggestion variants, regenerate, select/save, optional generated SVG art. Server-side AI adapter, local deterministic fake adapter for keyless demo, rate limits and generation timeouts, safe SVG sanitization and caching by normalized prompt+model+version. No arbitrary scripts, external URLs, foreignObject or unsafe XML; reject unsupported SVG. Expose contracted endpoints, tests for XSS, authorization, idempotency, cost limits and fallback. Open PR.

## Agent 5 — Speech + phrase checking (start only after backend/frontend integrations)
Work on `feat/voice` once first features are merged. Implement tap-to-record STT for dictation and phrase practice; TTS audio generation and caching; text normalization + acceptable answer variants with rule checks, LLM only for ambiguity and explanations, no grade penalties on STT uncertainty; record training outcomes. Voice navigation is a later scope; buttons remain primary. Feature flag when provider not configured. Telegram Android/iOS permissions must be manually tested; do not claim background audio is supported without testing. Add tests and open PR.

## Agent 6 — Integrator / QA
After PRs, review contract adherence, resolve migrations and dependencies, merge sequentially; run compose build, migrations, seeds, API and frontend tests, attempt a real end-to-end session; test browser and Telegram, auth, safe association saving, repeat requests, rate limits, CORS and fallback without paid API keys. Document known issues and launch instructions, open fix PR if needed.

## Recommended sequence
Wave 0: Architect only.
Wave 1 parallel: Backend, Frontend, Content. Mnemonics may start in separate worktree after DB ownership agreed.
Wave 2: Integrate + test.
Wave 3: Speech and voice features only if Wave 2 passes. Business pilot needs a polished core, not untested voice.
