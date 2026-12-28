# Английский с нуля — MVP

Авторский тренажёр английского языка для Telegram Mini App и браузера. Первый этап:
16 уроков в плане, один наполненный урок с теорией и упражнениями, 112 слов,
редактируемые личные ассоциации, проверка ответов и сохранение прогресса.
Письменная тренировка с серверным дедлайном (5 секунд), личный словарь, пассивная
аудиотренировка с локальной TTS-озвучкой eSpeak NG и кешем S3. Личные
ассоциации, история предложений, безопасные SVG и квоты; демо-генератор без
внешних ключей. Диктовка локальная (Vosk + FFmpeg, без API-ключа), а для
реальной генерации предусмотрен внутренний шлюз LiteLLM с одной моделью.

## Быстрый запуск через Docker Compose

Требуются Docker Desktop/Engine с Compose v2 и доступ на чтение к приватной библиотеке
[MetaORM](https://github.com/kalentivan/metaorm). Backend использует **uv**, а не pip.

1. Общие параметры находятся в `env/config.env`. Скопируйте `env/secrets.env.example` в `env/secrets.env` и заполните обязательные секреты
   случайными значениями (для пароля PostgreSQL используйте hex без спецсимволов). Обязательны POSTGRES_PASSWORD, SESSION_SECRET, MINIO_ROOT_PASSWORD, S3_SECRET_KEY и GRAFANA_ADMIN_PASSWORD.
   Генерация каждого значения: `uv run --no-project python -c "import secrets; print(secrets.token_hex(32))"`.
2. В терминале задайте **METAORM_GITHUB_TOKEN** — GitHub-токен только для чтения
   содержимого репозитория metaorm. Он передаётся при сборке как BuildKit secret
   и не попадает в образ. Не добавляйте токен в файлы репозитория.
3. Запустите:

```bash
docker compose --env-file env/config.env --env-file env/secrets.env up --build
```

- Приложение: http://localhost:8080
- Swagger: http://localhost:8000/docs
- Здоровье API: http://localhost:8000/health
- Готовность БД и S3: http://localhost:8000/ready
- Grafana (дашборд журналов): http://localhost:3000
- MinIO Console: http://localhost:9001; S3: http://localhost:9000

PostgreSQL 17 запускается с именованным томом. Одноразовый сервис `migrate`
выполняет Alembic upgrade, идемпотентный импорт курса и публикацию приватного
снимка в MinIO до запуска API/бота. Образ MinIO собирается из фиксированных
официальных исходников (первая сборка может занять несколько минут). Loki и Promtail собирают журналы контейнеров;
Grafana автоматически получает источник и дашборд. Все данные сохраняются в
именованных томах. Подробнее: [журналы и S3](docs/observability-storage.md).
При выключенном токене бот корректно завершает работу. Для обновления учебных
материалов: `docker compose --env-file env/config.env --env-file env/secrets.env run --rm migrate`.

Не используйте `DEV_AUTH=true` на публичном сервере; этот режим работает только
при `APP_ENV=development`. Порты опубликованы только на localhost. Для Telegram
в production нужен публичный **HTTPS** reverse proxy до frontend, секрет сессии,
`TELEGRAM_BOT_TOKEN`, `WEBAPP_URL` и `DEV_AUTH=false`.

## Локальная разработка без Docker

Python 3.14, uv, Node 24, npm, PostgreSQL. Из корня репозитория, после настройки
обычной Git-аутентификации для чтения приватной MetaORM:

```bash
uv sync --locked
uv lock --check
```

Укажите `DATABASE_URL=postgresql+asyncpg://eng:пароль@localhost:5432/eng`
в локальном `env/secrets.env` (БД и роль должны существовать). `PYTHONPATH=.` уже задан в `env/config.env`. Команды из корня:

```bash
uv run --env-file env/config.env --env-file env/secrets.env alembic upgrade head
uv run --env-file env/config.env --env-file env/secrets.env python -m backend.app.core.seed
uv run --env-file env/config.env --env-file env/secrets.env uvicorn backend.app.main:create_app --factory --port 8000
```

Для локальной озвучки установите eSpeak NG и задайте `TTS_ENABLED=true`. Если
движка нет, выключите флаг; письменные функции сохраняются. В Docker eSpeak NG
установлен автоматически.

В другом терминале:

```bash
cd frontend
npm ci
npm run dev
```

Vite проксирует `/api` в локальный API. Бот: `uv run --env-file env/config.env --env-file env/secrets.env python -m bot.main`
из корня (опционально). В production отдельный веб-сайт поддерживает Telegram OIDC
(см. настройку подписок); браузерный деморежим доступен локально.

## Провайдеры и приватность

- `AI_PROVIDER=demo` — локальные вариативные подсказки и текстовые SVG-карточки,
  явно помеченные как демо. Для настоящих смысловых иллюстраций включите
  `AI_PROVIDER=litellm`, задайте `LLM_MODEL`, `LLM_API_BASE`,
  `LLM_API_KEY` (ключ внешнего провайдера) и отдельный
  `LITELLM_MASTER_KEY=sk-...` (внутренний секрет), затем запустите
  `docker compose --env-file env/config.env --env-file env/secrets.env --profile llm up --build`. Профиль не нужен для демо. Старые `AI_PROVIDER=compatible`,
  `AI_BASE_URL` и `AI_API_KEY` заменены настройками выше.
  Backend обращается только к LiteLLM, фиксированный алиас `eng-chat`,
  без БД, очередей и streaming. До трёх попыток суммарно при временных
  ошибках; неверный ключ/запрос не повторяется. Ретраи самого LiteLLM выключены.
- `STT_ENABLED=true` — локальная русская диктовка, Vosk и FFmpeg,
  без ключей и передачи записи внешнему провайдеру. Docker загружает модель
  при сборке, при работе сети не требуется. Запись по кнопке, до 10 секунд,
  до 3 МБ; транскрипт вставляется в поле, но не сохраняется автоматически.
  Диктовка требует HTTPS/localhost и проверки разрешений WebView на устройствах.
  Для локальной разработки без Docker установите FFmpeg, скачайте
  [vosk-model-small-ru-0.22.zip](https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip),
  распакуйте в `models/` и укажите `STT_MODEL_PATH=models/vosk-model-small-ru-0.22`.
  Модель небольшая, точность зависит от произношения и шума; текст можно исправлять.
  Проверка `infra/smoke_stt.py` использует контрольный WAV из публикации модели,
  `infra/smoke_litellm.py` — реальный LiteLLM с имитацией внешнего провайдера.
- По умолчанию до 20 операций на пользователя за 24 часа и 6 за минуту.
  Ключи только на сервере, запросы с ограничением времени и длины результата.
  Кеш SVG персональный; иллюстрация становится доступной только владельцу.
  Неудачные генерации учитываются в квоте и не перезаписывают прежний результат.


## Подписки и веб-оплата

| Период | Стоимость |
|---|---:|
| Первые 7 дней | Бесплатно |
| 1 месяц | 390 ₽ |
| 2 месяца | 680 ₽ |
| 1 год | 3900 ₽ |

Пробный период начинается один раз при первом обращении к статусу или учебным
функциям **после включения биллинга** (включая ранее созданные аккаунты).
После истечения возвращается HTTP 402 для учебных функций; профиль, прогресс
и статус доступны. Команда бота `/subscription` показывает срок доступа. Раннее продление добавляет календарные месяцы к действующему
сроку; повторное уведомление не продлевает срок. Автосписаний нет.

По умолчанию биллинг выключен до подготовки кассы. Рублёвый шлюз Robokassa
используется только на самостоятельном сайте, не в Telegram Mini App.
Покупатель открывает этот сайт независимо от бота и входит через Telegram
OIDC (один и тот же Telegram ID). В Mini App нет ссылки на внешнюю кассу и
рублёвых тарифов. Для продаж цифровых услуг непосредственно в Telegram
понадобится отдельная интеграция Telegram Stars.

### Настройка перед приёмом денег

1. Зарегистрировать магазин Robokassa, пройти проверку; согласовать фискализацию
   и автоматические чеки с провайдером применительно к статусу продавца.
   Для НПД — подключить Робочеки СМЗ и согласовать формирование чека по
   описанию платежа без параметра Receipt. Для иных кассовых схем может
   понадобиться поддержка номенклатуры Receipt; текущий адаптер её не передаёт.
   До боевого запуска проверить выдачу чеков, условия возврата и документы магазина.
2. В технических настройках магазина выбрать **SHA-256**, POST ResultURL:
   `https://pay.example.ru/api/v1/billing/robokassa/result`.
   SuccessURL и FailURL (GET): `https://pay.example.ru/subscription`.
   Только подписанный ResultURL с точной суммой подтверждает платёж;
   возврат браузера на сайт не считается оплатой.
3. Настроить два отдельных HTTPS-имени: `WEBAPP_URL=https://mini.example.ru`
   и `BILLING_WEB_ORIGIN=https://pay.example.ru` (без завершающего слеша).
   Оба направить на frontend nginx с сохранением исходного Host. В BotFather
   настроить Telegram Login, разрешить callback
   `https://pay.example.ru/api/v1/auth/web/callback`.
   Задать в серверном окружении `TELEGRAM_LOGIN_CLIENT_ID`,
   `TELEGRAM_LOGIN_CLIENT_SECRET`, `ROBOKASSA_MERCHANT_LOGIN`,
   `ROBOKASSA_PASSWORD1` и `ROBOKASSA_PASSWORD2`. Не коммитить секреты.
4. Сначала проверить на отдельной тестовой БД: `APP_ENV=development`,
   `BILLING_TEST_MODE=true`, `BILLING_ENABLED=true` и **тестовые** пароли
   кассы; локальный dev-вход допустим только в тестовом окружении.
   Боевой режим: `APP_ENV=production`, `DEV_AUTH=false`,
   `BILLING_TEST_MODE=false`, боевые пароли и `BILLING_ENABLED=true`.
   Перед включением перенести только необходимые рабочие данные, не тестовые счета.
5. Если подтверждён полный возврат через кабинет провайдера, отразить его
   в журнале приложения:
   `docker compose --env-file env/config.env --env-file env/secrets.env exec api python -m backend.app.billing.reconcile --invoice 123 --confirmed-full-refund`.
   Команда не перечисляет деньги, а исключает уже возвращённый платёж из срока доступа.
   Частичные возвраты и автоматическая сверка возвратов пока не реализованы.

Справка: [Robokassa](https://docs.robokassa.ru/), [Telegram Login](https://core.telegram.org/bots/telegram-login),
[Telegram Stars](https://core.telegram.org/bots/payments-stars).

## Проверки

```bash
uv run ruff check backend/app backend/tests bot
uv run pytest -q
uv run --env-file env/config.env --env-file env/secrets.env alembic check
cd frontend
npm run build
```

Для тестов PostgreSQL задайте `TEST_DATABASE_URL` на **отдельную тестовую БД**,
затем `uv run pytest -q`. Без переменной тесты используют временный SQLite,
но рабочая БД приложения — PostgreSQL. Проверки включают подпись Telegram,
срок действия, JWT, запрет dev-режима, принадлежность данных, повтор попытки,
миграцию, импорт и прогресс. Для CI нужно добавить секрет `METAORM_READ_TOKEN`
в Settings → Secrets and variables → Actions этого репозитория. CI также
собирает и запускает полный Compose, проверяя API через frontend. Для
отдельного тестового экземпляра с `DEV_AUTH=true`, `AI_PROVIDER=demo`,
`TTS_ENABLED=true` сквозной HTTP-тест можно повторить командой
`python infra/smoke_application.py` (создаёт тестового пользователя).

Для обновления контракта (не меняйте без согласования):

```bash
uv run --env-file env/config.env --env-file env/secrets.env python -m backend.app.core.export_openapi
cd frontend
npm run generate:api
npm run build
```

## Архитектура

- `backend/app/` — один FastAPI-процесс, предметные модули, модели MetaORM,
  Pydantic DTO/схемы, репозитории и сервисы.
- `backend/migrations/` — единственная цепочка Alembic; конфигурация в корне.
- `frontend/` — Vue 3, TypeScript, Vite, Pinia, Vue Router; API-типы из OpenAPI.
- `bot/` — Aiogram-адаптер, использует те же сервисы, что и API.
- `content/` — оригинальные JSON-материалы курса и словаря.
- `infra/` — Loki, Promtail, Grafana и политика приватного S3-бакета MinIO.
- `pyproject.toml`, `uv.lock` в корне; MetaORM скачивается из Git,
  исходники в рабочем дереве eng_bot не дублируются.

Контракты: [ADR](docs/decisions/0001-architecture.md) · [Модель данных](docs/data-model.md)
· [API](docs/openapi-contract.md) · [Формат материалов](docs/content-format.md)
· [План агентов](docs/CODEX_PROMPTS.md)

## Файлы окружения

- `env/config.env` — общие параметры, версия хранится в Git.
- `env/secrets.env.example` — шаблон без реальных секретов. Один раз скопируйте его в `env/secrets.env` (в Windows PowerShell: `Copy-Item env/secrets.env.example env/secrets.env`). Рабочий файл исключён из Git и Docker build context. Не перезаписывайте его при обновлении проекта.
- Если раньше использовали корневой `.env`, перенесите общие настройки в `env/config.env`, а действующие пароли, токены и при необходимости DATABASE_URL — в `env/secrets.env`. **Не меняйте действующий пароль PostgreSQL без синхронного обновления роли в существующей БД.** После проверки удалите старый локальный файл; не коммитьте его.
- Compose и uv получают оба файла явно, переменные терминала имеют приоритет. Для локального Python используйте `uv run --env-file env/config.env --env-file env/secrets.env ...`; тесты и CI могут передавать окружение напрямую, без пользовательского файла секретов.
- Токен чтения MetaORM `METAORM_GITHUB_TOKEN` по-прежнему задаётся в терминале как BuildKit secret.
