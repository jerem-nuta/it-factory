# The container registry of IT Factory (2.7b): the program zot (Apache 2.0, https://github.com/project-zot/zot), from its own release, put on the
# base image that IT Factory uses already: nothing else is taken from a registry. Built by scripts/setup-registry.sh, which checks the SHA-256.
ARG BASE_IMAGE=python:3.13-slim
FROM ${BASE_IMAGE}
LABEL org.opencontainers.image.title="IT Factory registry"
RUN mkdir -p -m 700 /registry && chown 10001:10001 /registry
COPY --chmod=755 zot /usr/local/bin/zot
USER 10001:10001
EXPOSE 5443
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python3", "-c", "import socket; socket.create_connection(('127.0.0.1', 5443), 4).close()"]
ENTRYPOINT ["zot", "serve", "/conf/config.json"]
