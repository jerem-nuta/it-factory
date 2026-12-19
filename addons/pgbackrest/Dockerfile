# The it-factory-pg image (2.3b, Restore to any minute): the PostgreSQL that comes with IT Factory, with pgBackRest, which
# sends each change (WAL) and the backups to a bucket of Nutanix Objects. Built on each server by scripts/pitr.sh when
# Maintenance, Restore to any minute, Turn it on runs. The image of three servers (addons/patroni) has pgBackRest too.
# Without Internet, give in .env a copy of PostgreSQL's image kept in Harbor (POSTGRES_BASE), whose apt sources point to
# a mirror of deb.debian.org and apt.postgresql.org.
ARG BASE=postgres:18
FROM ${BASE}
LABEL org.opencontainers.image.title="IT Factory: PostgreSQL with pgBackRest"
# Tried as postgres: from 2.59 pgBackRest refuses to run as root.
RUN apt-get update \
 && apt-get install -y --no-install-recommends pgbackrest \
 && rm -rf /var/lib/apt/lists/* \
 && su postgres -s /bin/sh -c "pgbackrest version"
