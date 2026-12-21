# syntax=docker/dockerfile:1.7
# Multi-arch (linux/amd64 + linux/arm64) image for Synology Container Manager.

FROM python:3.12-slim AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY src ./src
RUN pip install --prefix=/install .

FROM python:3.12-slim
LABEL org.opencontainers.image.title="ShareCellar" \
      org.opencontainers.image.description="Archive les anciens fichiers SharePoint sur un NAS" \
      org.opencontainers.image.source="https://github.com/nestyxx/sharecellar" \
      org.opencontainers.image.licenses="Apache-2.0"
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    SHARECELLAR_CONFIG=/config/config.yaml
COPY --from=build /install /usr/local
# Non-root by default. On a NAS, override with `user: "<uid>:<gid>"` in compose so the
# container can write to the shared folder (see docs/synology.md).
RUN useradd --system --uid 10001 --create-home sharecellar \
 && mkdir -p /config /data /archive && chown sharecellar /data /archive
USER sharecellar
VOLUME ["/config", "/data", "/archive"]
EXPOSE 8080
HEALTHCHECK --interval=60s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=4).status==200 else 1)"
ENTRYPOINT ["sharecellar"]
CMD ["serve"]
