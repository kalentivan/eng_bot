# Модель данных v1

База PostgreSQL, миграции `0001` и `0002`. Метаданные таблиц формируются MetaORM/SQLModel,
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
| associations | id, user_id → users, word_id → words, text, updated_at | UNIQUE(user_id, word_id); обновляется только владельцем; текст до 2000 символов |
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

## Предлагаемое расширение (не мигрировано)

**AI:** association_suggestions(id, user_id, word_id, text, provider, model,
prompt_version, created_at, status); image_cache(id, cache_key UNIQUE, sanitized_svg,
created_at); ai_generations(id, user_id, request_id, kind, status, token_usage,
cost, created_at), UNIQUE(user_id, request_id). При выборе варианта ассоциация
сохраняется в associations; список подсказок персонален, общий кеш не содержит
личного текста и ключей. Квота/лимиты атомарно резервируются до вызова.

**Voice:** speech_assets(id, kind, content_hash, provider, mime, storage_key);
training attempts могут ссылаться на текст распознавания и надёжность,
voice submissions с UNIQUE(user_id, request_id), связаны с тренировочной сессией.
Ненадёжное распознавание не считается ошибкой ученика. Миграции и контракты
расширения согласовываются до реализации.

Миграция 0002 переносит существующие сохранённые ассоциации в личный словарь и сохраняет старые результаты (длительность неизвестна, поэтому 0). Серверная выдача задания обязательна для новых попыток. Точность рассчитывается по correct/incorrect; timeout отдельно. Процент урока — уникальные верные упражнения / все упражнения × 100.
