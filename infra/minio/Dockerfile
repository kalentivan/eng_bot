# Официальные community-образы MinIO и mc больше не полагаются на доступность
# старых registry-тегов. Собираем версии из неизменяемых upstream-ревизий.
FROM golang:1.24.9-bookworm AS builder
ENV CGO_ENABLED=0 GOTOOLCHAIN=local
WORKDIR /src
RUN mkdir -p /out
RUN git clone --depth 1 --branch RELEASE.2025-10-15T17-29-55Z https://github.com/minio/minio.git minio \
    && test "$(git -C minio rev-parse HEAD)" = 9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a \
    && cd minio \
    && MINIO_RELEASE=RELEASE go run buildscripts/gen-ldflags.go '2025-10-15T17:29:55Z' > /tmp/minio-flags \
    && go build -trimpath -tags kqueue -ldflags "$(cat /tmp/minio-flags)" -o /out/minio .
WORKDIR /src
RUN git clone --depth 1 --branch RELEASE.2025-08-13T08-35-41Z https://github.com/minio/mc.git mc \
    && test "$(git -C mc rev-parse HEAD)" = 7394ce0dd2a80935aded936b09fa12cbb3cb8096 \
    && cd mc \
    && MC_RELEASE=RELEASE go run buildscripts/gen-ldflags.go '2025-08-13T08:35:41Z' > /tmp/mc-flags \
    && go build -trimpath -tags kqueue -ldflags "$(cat /tmp/mc-flags)" -o /out/mc .

FROM alpine:3.22
RUN apk add --no-cache ca-certificates \
    && addgroup -S -g 10001 minio \
    && adduser -S -u 10001 -G minio -h /home/minio minio \
    && mkdir -p /data \
    && chown -R minio:minio /data /home/minio
COPY --from=builder /out/minio /out/mc /usr/local/bin/
COPY --from=builder /src/minio/LICENSE /usr/share/licenses/minio/LICENSE
COPY --from=builder /src/mc/LICENSE /usr/share/licenses/mc/LICENSE
LABEL org.opencontainers.image.source="https://github.com/minio/minio" \
      org.opencontainers.image.revision="9e49d5e7a648f00e26f2246f4dc28e6b07f8c84a"
USER minio
ENV HOME=/home/minio
EXPOSE 9000 9001
ENTRYPOINT ["/usr/local/bin/minio"]
