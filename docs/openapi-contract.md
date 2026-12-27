# Контракт HTTP API v1

Машиночитаемый источник: `docs/openapi.json` (генерируется из FastAPI).
Frontend использует TypeScript-типы `frontend/src/api/schema.d.ts`,
генерируемые openapi-typescript. Swagger: `/docs`, схема: `/openapi.json`.

Префикс `/api/v1`. JSON UTF-8. Все идентификаторы UUID string. Время — ISO 8601 UTC
(PostgreSQL). Авторизация: `Authorization: Bearer <access_token>`.
HTTP 401 — недействительная/отсутствующая сессия, 404 — сущность недоступна,
409 — конфликт идемпотентного запроса, 422 — ошибка валидации.
Ответ ошибки: `{"detail":"сообщение"}` (422 — стандартный массив FastAPI).

## Реализовано

| Метод | Путь | Вход | Выход |
|---|---|---|---|
| GET | /health (без префикса) | — | {"status":"ok"} |
| GET | /ready (без префикса) | — | 200 ok или 503 unavailable |
| GET | /config | — | dev_auth, ai_enabled, voice_enabled, tts_enabled, written_limit_seconds |
| POST | /auth/telegram | {init_data} | Session: access_token, token_type, expires_in, user {id,name} |
| POST | /auth/dev | {device_id: UUID} | Session; 404 если DEV_AUTH выключен |
| GET | /auth/me | bearer | UserView {id,name} |
| GET | /courses | bearer | Course[] {id,slug,title} |
| GET | /lessons | course_id? | Lesson[] (в том числе черновики), по позиции |
| GET | /lessons/{lesson_id} | UUID | Lesson {id,course_id,position,title,summary,published,video_url,blocks[]} |
| GET | /lessons/{lesson_id}/exercises | UUID | ExerciseView[] (id,lesson_id,position,kind,prompt,options[]) |
| GET | /lessons/{lesson_id}/words | UUID | Word[] (словарь урока) |
| GET | /words/personal | offset, limit, search | Word[] только пользователя |
| PUT | /words/{word_id}/personal | UUID | PersonalWord |
| GET | /words | offset=0, limit=50 (1..200) | Word[] {id,english,russian,transcription,example}, по english |
| GET | /words/{word_id} | UUID | Word |
| GET | /words/{word_id}/association | UUID | AssociationView {id,word_id,text,updated_at} или null |
| PUT | /words/{word_id}/association | {text} до 2000 знаков | AssociationView |
| POST | /training/sessions | {mode: written/audio}? | 201 TrainingSession {id,user_id,created_at} |
| GET | /training/audio | lesson_id? | AudioPhrase[] с двумя сторонами (только пассивное обучение) |
| POST | /training/sessions/{session_id}/listens | {exercise_id,request_id,direction} | AudioListen |
| GET | /speech/words/{word_id} | UUID | WAV |
| GET | /speech/phrases/{exercise_id} | language=ru/en | WAV |
| GET | /training/phrases | bearer | ExerciseView[] типа phrase |
| POST | /exercises/{exercise_id}/ticket | {request_id,session_id?,direction?} | TicketView {id,prompt,options,deadline,remaining_ms,direction} |
| POST | /exercises/{exercise_id}/attempts | {request_id: ticket.id,answer,session_id?} | AttemptView {id,request_id,exercise_id,answer,correct,status,duration_ms,direction,correct_answer,explanation,created_at,session_id} |
| GET | /progress | bearer | Progress {attempts,correct_attempts,incorrect_attempts,timeout_attempts,accuracy,personal_words,audio_listens,completed_lessons,lessons:[{lesson_id,total,correct,completed,percentage}]} |

Кроме health/ready/config/login все операции требуют сессию. Пользователь
определяется по JWT, не передаётся в body. Telegram login не принимает
отдельный telegram_id. Методы GET ассоциации и PUT всегда ограничены
авторизованным пользователем. Упражнения опубликованного урока проверяются
сервером. Нормализация Unicode NFKC, casefold, пробельные символы,
типографский апостроф и финальная пунктуация. Допустимые варианты не отдаются
клиенту через письменный API до проверки; правильный ответ и объяснение возвращаются после попытки. Пассивный аудиорежим намеренно содержит обе стороны. Выдача идемпотентна по request_id, завершение по UUID выданного задания; после серверного дедлайна результат timeout независимо от правильности. Тайм-аут исключён из точности, прослушивание не является попыткой.

## Контракты будущих интеграций (ещё не реализованы)

- POST /words/{word_id}/association/suggestions: {request_id} → suggestion
  {id,text,created_at}; GET на том же пути — история пользователя;
  PUT /words/{word_id}/association по-прежнему сохраняет выбранный текст.
- POST /words/{word_id}/association/image: {request_id,suggestion_id?}
  → {image_id,status}; GET /images/{image_id} → безопасный SVG/изображение,
  не raw HTML. Валидация whitelist, запрет скриптов, on* атрибутов,
  внешних href, foreignObject; не отдавать произвольный XML.
- POST /training/sessions/{session_id}/speech: multipart {audio,request_id,exercise_id}
  → {transcript,confidence,attempt?}; только сессия пользователя.
- POST /speech/tts: {text,language,request_id} → {asset_id,status};
  GET /speech/assets/{asset_id} — авторизованная выдача с корректным MIME.
- Провайдеры серверные; лимиты на пользователя/запрос, bounded timeout, retries
  только для транзиентных ошибок, кеш по нормализованному промпту/модели/версии.
  Возможна детерминированная заглушка без ключей. Реализация должна быть
  согласована с владельцами доменов и покрыта тестами до активации flags.
