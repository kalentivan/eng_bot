#!/bin/sh
# Сквозная проверка инфраструктуры без доступа к приватной MetaORM.
set -eu
docker compose build minio
docker compose up -d --no-build minio loki promtail grafana
docker compose run --rm --no-deps minio-init
docker compose run --rm --no-deps minio-init
# Проверяем права прикладного пользователя, запись, чтение и удаление.
docker compose run --rm --no-deps --entrypoint /bin/sh minio-init -ec '
  mc alias set app http://minio:9000 "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null
  printf "test-s3" | mc pipe app/eng-materials/smoke-test >/dev/null
  test "$(mc cat app/eng-materials/smoke-test)" = test-s3
  mc rm app/eng-materials/smoke-test >/dev/null
  if mc mb app/forbidden-bucket >/dev/null 2>&1; then
    echo "Прикладной пользователь получил лишние права" >&2
    exit 1
  fi
'
# Внешний Docker-контейнер с теми же Compose-метками проверяет Docker discovery.
docker run -d --name eng-log-smoke \
  --label com.docker.compose.project=eng-trainer \
  --label com.docker.compose.service=smoke \
  --entrypoint /bin/sh eng-trainer-minio:2025-10-15 \
  -c 'sleep 10; echo "{\"level\":\"WARNING\",\"message\":\"smoke-compose\",\"trace_id\":\"smoke-trace\"}"; sleep 90'
trap 'docker rm -f eng-log-smoke >/dev/null 2>&1 || true' EXIT
grafana="http://127.0.0.1:${GRAFANA_PORT:-3000}"
auth="${GRAFANA_ADMIN_USER:-admin}:$GRAFANA_ADMIN_PASSWORD"
attempt=0
until curl -fsS --user "$auth" "$grafana/api/dashboards/uid/eng-trainer-logs" >/dev/null 2>&1; do
  attempt=$((attempt + 1))
  test "$attempt" -lt 60
  sleep 2
done
attempt=0
until curl -fsSG --user "$auth" "$grafana/api/datasources/proxy/uid/eng-loki/loki/api/v1/query_range" \
  --data-urlencode 'query={job="eng-trainer",service="smoke",level="WARNING"} |= "smoke-trace"' \
  | grep -q 'smoke-trace'; do
  attempt=$((attempt + 1))
  test "$attempt" -lt 60
  sleep 2
done
echo "MinIO, Loki, Promtail и Grafana: сквозная проверка прошла"
