# Формат учебных материалов

Файлы `content/course.json`, `content/words.json` — UTF-8, оригинальный текст.
Проверяются Pydantic-схемами `backend/app/core/content_schema.py` при seed.
Ключи `key` и `slug` — стабильные ASCII slug (a-z, 0-9, дефис).
Не изменяйте ключи уже импортированных сущностей: они входят в UUIDv5.

## Course

```json
{
  "slug": "english-starter",
  "title": "Английский с нуля",
  "lessons": [
    {
      "key": "to-be",
      "position": 1,
      "title": "Глагол to be",
      "summary": "Описание",
      "published": true,
      "blocks": [
        {"type": "theory", "title": "Правило", "text": "I am ready."},
        {"type": "table", "title": "Формы", "columns": ["Подлежащее", "Форма"], "rows": [["I", "am"]]}
      ],
      "exercises": [
        {"key": "i-am", "kind": "choice", "prompt": "I ___ ready.", "options": ["am", "is", "are"], "accepted_answers": ["am"], "explanation": "С I используется am."}
      ]
    }
  ]
}
```

В полном файле ровно 16 уроков с уникальными позициями и ключами.
Опубликованный урок должен иметь блоки и упражнения; черновики имеют
`published: false`, пустые exercises. В блоках запрещён произвольный HTML:
frontend отображает только текст и таблицы. Типы:

- theory, example, diagram: title, text (схема читается как короткий текст).
- table: title, columns[], rows[][]; одинаковое число столбцов.
- quiz, vocabulary, voice-training: title, text, ссылки на сценарии.
  Упражнения отдельны от блоков, чтобы не раскрывать accepted_answers.
- kind choice: минимум 2 options, допустимые варианты присутствуют в options;
  text и phrase: варианты accepted_answers и объяснение; options может быть пустым.

## Dictionary

```json
[
  {"english":"ready","russian":"готовый","example":"I am ready."}
]
```

Слова уникальны без учёта регистра. Фразы хранятся как упражнения типа phrase
и доступны в текстовом тренажёре. Импорт `python -m backend.app.core.seed` в одной
транзакции выполняет upsert по стабильному UUID, не удаляет прогресс/ассоциации,
не сбрасывает попытки. Переупорядочение уникальных позиций уже существующего
контента требует отдельной миграции; первый импорт и повторный импорт безопасны.
Содержание написано для MVP; расширение и независимая языковая редактура —
задача агента content.

Урок может содержать `video_url` (HTTPS-ссылка на разрешённый источник либо null) и `words` (список написаний из words.json). У слова необязательная транскрипция `transcription`. Импорт обновляет учебные привязки и не удаляет личные записи.
