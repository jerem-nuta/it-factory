# The it-factory-ztf image (2.2): ZTF's own image, plus the job server of IT Factory.
# scripts/setup-ztf.sh builds it: first ZTF from its Dockerfile at the pinned tag (target "runtime"), then this.
# The job server uses the Python standard library only: nothing is added to ZTF's own packages.
ARG ZTF_BASE=it-factory-ztf-base:2.1.1
FROM ${ZTF_BASE}

USER root
COPY jobs.py /opt/it-factory-ztf/jobs.py
# /state keeps each cluster's ZTF state (a volume); /run/ztf is a tmpfs for the files of one job, passwords included.
RUN mkdir -p /state /run/ztf && chown ztf:ztf /state /run/ztf && chmod 700 /state /run/ztf
USER ztf
WORKDIR /home/ztf
ENV ZTF_STATE=/state ZTF_WORK=/run/ztf ZTF_TOKEN_FILE=/run/secrets/addons/ztf.token PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8790
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8790/health', timeout=4)"]
ENTRYPOINT ["python", "/opt/it-factory-ztf/jobs.py"]
