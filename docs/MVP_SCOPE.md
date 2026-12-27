# English Trainer MVP — product brief

Goal: demonstrate to 10–20 language schools a useful supplementary English-learning tool that does not require replacing their curriculum. Buttons are primary; voice follows after the regular learning flow works.

## User journey
Open via Telegram bot/start or browser -> sign in -> list 16 original grammar lessons -> short theory cards/tables/diagrams -> answer exercises -> practice words and phrases -> see progress. Each word has personal editable mnemonic text; user may request another AI-generated association, save preferred one and request optional picture. Trainer initially plays a prompt or displays text and checks a typed/selected answer. Speech input and voice commands added in later waves.

## Phased scope
Phase A (demo): auth, lesson engine, original outline for 16 lessons (1–2 populated), 100+ word dictionary, basic exercises, mnemonic editing & saving, progress, responsive UI, Docker.
Phase B (AI): suggestion regeneration, selected association, safe SVG illustration generation and shared cache, quotas, voice TTS.
Phase C (speech): dictation STT, spoken exercise validation, saved attempts, voice commands later. Avoid reliance on background mic in Telegram Mini App.

## Non-goals
No multi-tenant school portal, schools/teacher accounts, subscriptions, video lecture replication, full original lecture content, 1600 generated phrases, complicated distributed architecture, AI pronunciation scoring. User-facing 16-lesson outline does not mean all 16 fully authored before the pilot.

## Technology assumptions
One FastAPI monolith; bot process is a separate adapter, **not separate API**. One Vue front end deployable inside Telegram and in browser. PostgreSQL stores users, lessons, words, associations, exercises and attempts. Voice adapters come later. Telegram authentication must validate signed initData server-side and expire stale auth; local bypass only in development.

## Definition of success
Working demo accessible to real users, one lesson fully traversable, words and mnemonic persists, answers checked and attempts recorded, 10–20 schools contacted, at least one interested in piloting. Verify product demand before expanding the system.

## ORM
Use ABIE's extended internal MetaORM, not the similarly named PyPI package. Preserve source confidentiality and record the source revision.
