#!/bin/sh
# Создаём бакет и отдельный сервисный аккаунт; секреты не выводим.
set -eu
attempt=0
until timeout 10 mc alias set eng http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null 2>&1 && timeout 10 mc ready eng >/dev/null 2>&1; do
  attempt=$((attempt + 1))
  if [ "$attempt" -ge 60 ]; then
    echo "MinIO недоступно после ожидания" >&2
    exit 1
  fi
  sleep 2
done
if [ "$MINIO_ROOT_USER" = "$S3_ACCESS_KEY" ]; then
  echo "S3_ACCESS_KEY должен отличаться от MINIO_ROOT_USER" >&2
  exit 1
fi
mc mb --ignore-existing eng/eng-materials
mc anonymous set none eng/eng-materials
# Повторное выполнение также обновляет ключ и политику при смене секрета.
mc admin user add eng "$S3_ACCESS_KEY" "$S3_SECRET_KEY" >/dev/null
mc admin policy create eng eng-materials-rw /setup/policy.json >/dev/null
# Сервер может вернуть XMinioAdminPolicyChangeAlreadyApplied при повторе.
if ! result=$(mc admin policy attach eng eng-materials-rw --user "$S3_ACCESS_KEY" 2>&1); then
  case "$result" in
    *"already in effect"*|*"XMinioAdminPolicyChangeAlreadyApplied"*) ;;
    *) echo "Не удалось назначить сервисную политику MinIO" >&2; exit 1 ;;
  esac
fi
echo "Приватный бакет eng-materials и сервисная политика готовы"
