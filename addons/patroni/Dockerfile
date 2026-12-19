# The it-factory-patroni image (2.3b, three servers): PostgreSQL 18 under Patroni, and etcd. One image, two containers
# of the Compose profile ha3 (pg and etcd), built on each server by Deployment and recovery, Add two servers.
# Without Internet, give copies kept in Harbor in .env: POSTGRES_IMAGE, BASE_IMAGE, ETCD_IMAGE, and PIP_INDEX_URL.
ARG POSTGRES_IMAGE=postgres:18
ARG BASE_IMAGE=python:3.13-slim
ARG ETCD_IMAGE=quay.io/coreos/etcd:v3.6.18

FROM ${ETCD_IMAGE} AS etcd

# Patroni in a folder of its own, with the Python of IT Factory's own image (the same Debian as PostgreSQL's image).
FROM ${BASE_IMAGE} AS patroni
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN python -m venv /opt/patroni \
 && /opt/patroni/bin/pip install --no-cache-dir --disable-pip-version-check --index-url "${PIP_INDEX_URL}" "patroni[etcd3,psycopg3]==4.1.6"

FROM ${POSTGRES_IMAGE}
LABEL org.opencontainers.image.title="IT Factory: PostgreSQL with Patroni, and etcd"
COPY --from=patroni /usr/local /usr/local
COPY --from=patroni /opt/patroni /opt/patroni
COPY --from=etcd /usr/local/bin/etcd /usr/local/bin/etcdctl /usr/local/bin/
# Checked here rather than at a failover: every part of Patroni that runs loads, and etcd starts. patroni.postgresql comes first: the
# other way round, Patroni 4.1 goes in a circle and does not load (corrected in 2.5e: this image was never built before).
RUN ldconfig \
 && /opt/patroni/bin/python -c "import ssl, json, psycopg, yaml, patroni.postgresql, patroni.ha, patroni.api, patroni.dcs.etcd3" \
 && /opt/patroni/bin/patroni --version && etcd --version > /dev/null \
 && install -d -m 700 -o postgres -g postgres /var/lib/etcd
# pgBackRest (Restore to any minute, scripts/pitr.sh): the archive of each change and the backups, in Nutanix Objects.
# Tried as postgres: from 2.59 pgBackRest refuses to run as root.
RUN apt-get update \
 && apt-get install -y --no-install-recommends pgbackrest \
 && rm -rf /var/lib/apt/lists/* \
 && su postgres -s /bin/sh -c "pgbackrest version"
ENV PATH=/opt/patroni/bin:$PATH
USER postgres
