# ADR 0001 — модульный монолит и границы MVP

Статус: принято для базового каркаса. Дата: 27.12.2026.

## Контекст и решение

Нужно продемонстрировать прикладной тренажёр школам без распределённой
инфраструктуры и платных API. Одна база и один HTTP backend достаточны;
Telegram — дополнительный вход, а не отдельная бизнес-система.

```mermaid
flowchart LR
  Browser["Браузер / Telegram WebView"] --> Web["Vue 3 / nginx"]
  Web --> API["FastAPI / API v1"]
  TG["Telegram Bot API"] --> Bot["Aiogram / polling"]
  API --> Services["Общие предметные сервисы"]
  Bot --> Services
  Services --> Repos["MetaORM repositories"]
  Repos --> DB[("PostgreSQL")]
  Seed["Alembic + импорт JSON"] --> DB
```

API и bot — разные процессы; код backend общий, каждый процесс имеет собственный
контейнер репозиториев и пул. Запуск через Compose: postgres, migrate, api,
frontend, bot. В frontend нет доступа к БД. NATS/Redis/Kubernetes не нужны.

## Стек и обоснование

Python 3.14 (совместим с ABIE и синтаксисом PEP 695), uv и lock, FastAPI +
Pydantic 2, PostgreSQL 17, Alembic, Vue 3 / TS / Pinia / Vue Router / Vite.
Frontend раздаёт nginx и проксирует запросы same-origin. Docker собирает
Python-зависимости из корневого pyproject; секрет доступа к Git — BuildKit secret.

Используется не PyPI-однофамилец, а расширенная MetaORM из ABIE:
`a8ae944461f8615231298dcbb6597f06ae854bf2`,
`src/libs/metaorm`. Изучены BaseRepository, BaseTable, контейнер транзакций,
фильтры, тесты CRUD SQLite и требования к PgBouncer. По разрешению владельца
выделена автономная библиотека `kalentivan/metaorm`, пакет `eng-metaorm==0.1.0`,
импорт `metaorm`, Git-ревизия `70f3def0a6c6c75c2e6dc468e0540c937fa5e524`.
Извлечены реальные CRUD, DTO/table/filter, транзакции, savepoint, пул,
локальный допуск и повтор подключения; отвязаны инфраструктурные Redis/NATS.
Пакет устанавливается uv **из Git**; локальный путь и vendoring не используются.

## Границы кода

Маршрутизатор → предметный сервис → репозиторий MetaORM → таблица/DTO.
Доступ к БД не из маршрутизаторов. Сервисы оркестрируют сценарий, репозиторий
использует общий контейнер и отвечает за SQL/атомарность. Все CRUD-операции
MetaORM используют транзакции. Для конкурентного upsert и идемпотентных попыток
применяется INSERT ON CONFLICT в репозитории, той же транзакцией MetaORM.
Модель данных и HTTP-контракты фиксируются отдельными документами.

Пользователь имеет внутренний UUID. Telegram initData проверяется на backend:
серверный HMAC, ограничение возраста/будущего времени, отсутствие повторных полей;
выдаётся JWT с issuer/audience/expiration. Dev-вход явно включается только
при APP_ENV=development; для production отключён. В браузере токен хранится
в sessionStorage, в Telegram используется подписанный initData. Это не готовая
система регистрации пользователей вне Telegram. Для production обеспечить HTTPS,
лимиты авторизации на edge, ротацию/управление секретом JWT.

## Разграничение этапов

- A: уроки, словарь, личные ассоциации, попытки, фразы текстом, прогресс.
- B: интерфейс MnemonicProvider, фальшивый детерминированный провайдер,
  будущие генерация/кеш/квоты/тайм-ауты; AI не вызывается на этапе A.
- C: интерфейс SpeechProvider; TTS/STT, аудио и проверки позже.
  Голосовые команды и фоновые микрофоны не входят в базовый MVP.

## Зоны ответственности следующих агентов

| Ветка | Зона изменений |
|---|---|
| feat/backend-learning | courses, lessons, vocabulary, exercises, training, progress, миграции |
| feat/frontend | frontend/ |
| feat/content | content/, docs/curriculum.md; контент по зафиксированной схеме |
| feat/ai-mnemonics | associations, integrations/ai; миграции согласовать с backend |
| feat/voice | integrations/speech, training voice API, frontend/src/features/voice |
| интегратор | CI, Compose, проверка контрактов и миграций, последовательное объединение PR |

Общие core/auth/users и root-конфигурацию менять только по согласованию.
Контракты API, формат материалов и схему БД менять отдельным PR.

## Дополнение: локальная диктовка и LiteLLM

STT работает в API локально: одна русская модель Vosk на CPU, FFmpeg
нормализует короткую запись. Сеть и внешние ключи не нужны. Обучающие
данные и квоты остаются в существующей БД, аудио не сохраняется.

Внешний ИИ подключается через отдельный внутренний контейнер LiteLLM
и сервис `integrations/llm/LLMService` в общем backend. Один алиас, одна
модель из окружения, без БД шлюза, стриминга, очередей и Codex.
До трёх попыток при временном сбое, не повторять постоянные ошибки.
Провайдеры мнемотехники не имеют прямого доступа к ключам внешних моделей.
