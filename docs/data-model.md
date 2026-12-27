# Модель данных v1

База PostgreSQL, миграции `0001`, `0002` и `0003`. Метаданные таблиц формируются MetaORM/SQLModel,
изолированы по предметным модулям. PK — UUID, сгенерированный приложением;
учебные записи используют UUIDv5 для идемпотентного импорта.

| Таблица | Поля и связи | Инварианты |
|---|---|---|
| users | id, telegram_id (BIGINT), dev_key, name | telegram_id UNIQUE; dev_key UNIQUE; внутренний UUID, одна ветка идентификации |
| courses | id, slug, title | slug UNIQUE |
| lessons | id, course_id → courses, position, title, summary, published, video_url (nullable), blocks JSON | UNIQUE(course_id, position), блоки по схеме content-format |
| words | id, english, russian, transcription (nullable), example | уникальный english, индекс |
| lesson_words | id, lesson_id → lessons, word_id → words | UNIQUE(lesson_id, word_id); учебная привязка |
| personal_words | id, user_id → users, word_id → words, created_at | UNIQUE(user_id, word_id); добавляется явно или вместе с ассоциацией |
| associations | id, user_id → users, word_id → words, text, image_id, image_description, updated_at | UNIQUE(user_id, word_id); обновляется только владельцем; текст до 2000 символов |
| exercises | id, lesson_id → lessons, position, kind, prompt, options JSON, accepted_answers JSON, explanation | UNIQUE(lesson_id, position), ответы только на сервере |
| training_sessions | id, user_id → users, mode, created_at | сессия принадлежит одному пользователю |
| attempt_tickets | id, user_id, exercise_id, client_request_id, issued_at, deadline, direction, session_id | UNIQUE(user_id, client_request_id); серверный идентификатор выдачи |
| audio_listens | id, user_id, exercise_id, session_id, request_id, direction, created_at | UNIQUE(user_id, request_id); не влияет на точность |
| attempts | id, user_id → users, exercise_id → exercises, request_id, answer, correct, status, duration_ms, direction, correct_answer, explanation, created_at, session_id → training_sessions (nullable) | UNIQUE(user_id, request_id); append-only; связь с сессией проверяется сервисом |

Индексы на FK пользовательских запросов и уроков/упражнений. Для MVP progress —
**вычисляемая проекция** истории attempts: все попытки, верные попытки, по каждому
уроку количество уникальных правильно выполненных упражнений; завершён только
опубликованный урок с хотя бы одним упражнением, если все упражнения решены.
Отдельная таблица progress не нужна; источник истины остаётся история.
Повтор того же request_id и тела возвращает прежнюю запись; другое тело — 409.
Сессия другого пользователя недоступна (404). Пользовательские UUID не принимаются
в запросах на чтение/изменение чужой ассоциации или прогресса.

## Мнемотехника и голос

Миграция 0003 создаёт `mnemonic_generations`: id, user_id, word_id (nullable
для STT), request_id, kind, status, input_hash, cache_key, text, svg, created_at.
UNIQUE(user_id, request_id). До обращения к провайдеру резервируется квота
под блокировкой строки пользователя в PostgreSQL. SVG и его описание хранятся
в приватной записи, а ассоциация ссылается на выбранную иллюстрацию.
При успехе обновление ассоциации и личного словаря выполняется в одной транзакции.
Текст диктовки не записывается в ассоциацию или историю провайдера.

Озвучки публичных фраз и слов сохраняются в MinIO по хешу текста, языка
и версии движка; в локальном режиме используется ограниченный кеш в памяти.
Активная оценка голосового ответа пока не реализована.

Миграция 0002 переносит существующие сохранённые ассоциации в личный словарь и сохраняет старые результаты (длительность неизвестна, поэтому 0). Серверная выдача задания обязательна для новых попыток. Точность рассчитывается по correct/incorrect; timeout отдельно. Процент урока — уникальные верные упражнения / все упражнения × 100.

## Биллинг (0004)

`users.trial_started_at` — время активации единственного семидневного пробного периода.
`payment_orders`: UUID, user_id, request_id, invoice_id (уникальный номер кассы),
plan_code, amount_kopecks (целое), months, status, test_mode, created_at, paid_at,
refunded_at. UNIQUE(user_id, request_id); статус pending → paid → refunded.
Сумма и срок фиксируются при создании. Собственный UUID счёта доступен только владельцу.
Статус доступа — вычисляемая проекция оплаченных, не возвращённых счетов нужного
режима, отсортированных по времени подтверждения, плюс пробный период.
