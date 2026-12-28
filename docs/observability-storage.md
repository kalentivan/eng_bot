# Журналы и объектное хранилище

## Перенос из ABIE

Источники: `kalentivan/ABIE`, ревизия `a8ae944461f8615231298dcbb6597f06ae854bf2`,
модули `src/core/logging/{config,context,decorators}.py`,
`src/infra/s3/s3_aws.py`, конфигурация `k8n/35-observability.yaml`.
Перенесены только необходимые компоненты. Логер находится в
`backend/app/core/logging`, S3-клиент — в `backend/app/integrations/s3`.
Из адаптации S3 исключены Selectel-специфичная статистика и Google Drive;
ошибки чтения/записи не скрываются под пустыми значениями. Только отсутствие
конкретного объекта при HEAD возвращает `False`.

## Логирование

В контейнерах Loguru пишет один JSON-объект на строку stdout, локально —
читаемый текст. Поля `service`, `level`, `timestamp`, местоположение в коде,
`message` и дополнительные поля из `bind` доступны в Grafana.

```python
from backend.app.core.logging import logger, logged_operation

@logged_operation("example.save")
async def save(user_id, word_id):
    logger.bind(user_id=user_id, word_id=word_id).info("Ассоциация сохранена")
```

- `trace_id` генерируется на каждый HTTP-запрос, переносится внутри async-контекста
  и возвращается как `X-Trace-ID`. Фильтрация в Grafana — по содержимому JSON.
- `INFO` — жизненный цикл, HTTP и значимые бизнес-события; `DEBUG` — детали
  операций; `WARNING` — деградация или HTTP 4xx/5xx; `ERROR` — исключения.
- `LOG_LEVEL=DEBUG` включает подробные логи, `HEALTH_LOG_MODE=off` скрывает
  успешные health/ready. Не логируем заголовки авторизации, тела запросов, токены,
  тексты ассоциаций и ответы учащегося. Структурированные секреты и известные
  форматы токенов маскируются; это дополнительная защита, а не повод логировать
  произвольные секреты. SDK S3 не переводится в DEBUG.
- Promtail через Docker API обнаруживает контейнеры проекта `eng-trainer`.
  Только `job`, `service`, `level` становятся метками Loki. Не использовать
  идентификаторы пользователя или запроса как метки высокой кардинальности.
- Loki: TSDB v13, файловый том, TTL 7 суток. Docker: до 3 файлов по 10 МБ на
  контейнер. Быстро завершившиеся одноразовые контейнеры могут не попасть в
  Docker discovery; их исходный журнал доступен через `docker compose --env-file env/config.env --env-file env/secrets.env logs migrate minio-init`.

### Просмотр

Grafana: http://localhost:3000 (учётная запись из `env/secrets.env`). Дашборд
**English Trainer → English Trainer — журналы** создаётся автоматически.
Панели: число сообщений, ошибки/предупреждения, общая лента, лента ошибок.
Фильтры по сервису и тексту. Примеры запросов Explore:

```logql
{job="eng-trainer", service="api"} | json
{job="eng-trainer", level=~"ERROR|CRITICAL"}
{job="eng-trainer", service="bot"}
```

Loki не опубликован на хосте, Grafana доступна только на loopback.
Docker socket монтируется в Promtail как read-only, однако доступ к Docker API
сам по себе привилегированный; запускать стек только на доверенном хосте.
Для production потребуется отдельная оценка доступа к логам, срока хранения,
объёма и обновления версий компонентов.

## MinIO / S3

Compose собирает один локальный образ с MinIO (официальная ревизия
`9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a`) и mc
(`7394ce0dd2a80935aded936b09fa12cbb3cb8096`). Старые публичные теги MinIO
вернули 401 при проверке, поэтому сборка не зависит от них. Исходники
[MinIO](https://github.com/minio/minio/tree/9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a)
и [mc](https://github.com/minio/mc/tree/7394ce0dd2a80935aded936b09fa12cbb3cb8096)
публичны, лицензии сохраняются внутри образа (AGPL).
Первая сборка требует доступа к GitHub и Go module proxy и может занять несколько минут.
Затем Compose запускает MinIO; `minio-init` создаёт приватный бакет
`eng-materials` и отдельного пользователя с правами только на этот бакет.
API не получает административные ключи. S3-клиент использует aioboto3
с асинхронным жизненным циклом, path-style, ограниченными таймаутами и ретраями;
доступны чтение, запись, HEAD, удаление, потоки, загрузка/выгрузка файлов
и временные подписанные ссылки. Ссылки подписываются для настроенного endpoint:
во внутренней сети Compose они не предназначены для браузера.

Сейчас хранилище используется при импорте курса: после успешного коммита БД
публикуются приватные снимки `curriculum/<sha256>/course.json` и
`curriculum/<sha256>/words.json`, затем манифест `curriculum/current.json`.
При повторном импорте того же материала ключи совпадают. Если публикация не
удалась, миграционный контейнер завершается с ошибкой; повторный импорт безопасен.
База остаётся источником данных для API; снимки содержат также правильные ответы,
поэтому не публикуются наружу. Хранилище готово для будущих аудио и изображений.

MinIO Console: http://localhost:9001, административная учётная запись
`MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`. S3 endpoint: http://localhost:9000.
В Compose S3 включён, для локальной разработки — опционален
(`S3_ENABLED=true` и параметры доступа). При включении S3 проверяется в `/ready`.

## Проверка на хосте с Docker

```bash
docker compose --env-file env/config.env --env-file env/secrets.env up --build -d
docker compose --env-file env/config.env --env-file env/secrets.env ps -a
docker compose --env-file env/config.env --env-file env/secrets.env logs migrate minio-init
curl -f http://localhost:8000/ready
```

Откройте Grafana, выберите сервис api, выполните запрос к Swagger/приложению:
должны появиться записи с полем trace_id. В консоли MinIO проверьте наличие
`curriculum/current.json` и двух версионных объектов. Повторный запуск
`docker compose --env-file env/config.env --env-file env/secrets.env run --rm migrate` не создаёт дубликаты ключей.

## Фактические проверки

- Тесты Python на SQLite и PostgreSQL: 15 успешных; схема Alembic согласована, экспорт OpenAPI не изменился.
- Loki 3.5.0 и Promtail 3.5.0: собственные валидаторы приняли конфигурации.
  При локальном запуске обеих программ реальная JSON-запись Loguru прошла
  через pipeline Promtail (файловый источник вместо недоступного Docker API)
  и была получена из Loki запросом по service, level и trace_id.
- S3-клиент: проверка HTTP через локальный S3-эмулятор Moto прошла, включая
  PUT/GET/HEAD, поток, файловую передачу, ссылку с подписью, DELETE
  и повторную публикацию снимка курса.
- Официальный исходник MinIO успешно скомпилирован отдельным Go toolchain
  версии 1.24.9. Локальный запуск без Docker заблокирован ограничениями
  песочницы (netlink: operation not permitted), поэтому полноценный
  Docker/MinIO smoke не считается пройденным локально.
- Docker Compose v2: конфигурация валидна. Отдельная задача CI
  `infrastructure` проверяет контейнеры, политики MinIO, Docker discovery,
  Grafana datasource/дашборд и Python S3-клиент на настоящем MinIO,
  независимо от приватной зависимости MetaORM.
- Первый полный контейнерный smoke в GitHub Actions прошёл успешно:
  [run 52142100098, infrastructure](https://github.com/kalentivan/eng_bot/actions/runs/52142100098).
  Подтверждены запуск образа из официального исходника, два выполнения init,
  запись/чтение/удаление с сервисной учётной записью, запрет создания чужого
  бакета, обнаружение контейнера Promtail и запрос через Grafana к Loki.
  Backend CI ожидает секрет `METAORM_READ_TOKEN`; frontend CI успешен.

- В следующем CI [run 52142913979](https://github.com/kalentivan/eng_bot/actions/runs/52142913979)
  отдельно прошла проверка **Python S3-клиента на настоящем MinIO**, включая
  передачу файлов, потоковое чтение, подписанные ссылки и публикацию снимков.
