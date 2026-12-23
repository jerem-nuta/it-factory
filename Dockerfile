# IT Factory. Build it with: docker compose build
# Behind a proxy or without Internet, give other sources: --build-arg BASE_IMAGE=... --build-arg PIP_INDEX_URL=...
ARG BASE_IMAGE=python:3.13-slim

FROM ${BASE_IMAGE} AS build
ARG PIP_INDEX_URL=https://pypi.org/simple
COPY requirements.txt /tmp/requirements.txt
# Ready-made wheels only, except pyVmomi: 8.0.3.0.1 is published as a source package alone, built here from it with setuptools and
# wheel taken from the same index (2.4e; until 2.4d the build stopped on it). tests/test_2_4e_image.py keeps this list in step.
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --no-cache-dir --disable-pip-version-check --only-binary=:all: --no-binary=pyvmomi --index-url "${PIP_INDEX_URL}" -r /tmp/requirements.txt

FROM ${BASE_IMAGE}
LABEL org.opencontainers.image.title="IT Factory"
ENV PATH=/opt/venv/bin:/usr/local/bin:/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# IT Factory runs as user 10001, never as root. /data only holds the address of the database after a move;
# /library, the files of the Software library (2.6g); /registry, the images of the container registry (2.7b), read here only to say the room left.
RUN mkdir -p -m 700 /data /library /registry && chown 10001:10001 /data /library /registry
COPY --from=build /opt/venv /opt/venv
COPY itfactory /app/itfactory
WORKDIR /app
USER 10001:10001
EXPOSE 8080 8443
HEALTHCHECK --interval=15s --timeout=6s --start-period=60s --retries=4 CMD ["python", "-m", "itfactory", "healthcheck"]
ENTRYPOINT ["python", "-m", "itfactory"]
CMD ["serve"]
