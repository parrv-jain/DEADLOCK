# From the root of the repository:
#   docker build -f deploy/backend.Dockerfile --target server -t deadlock-backend .
#   docker build -f deploy/backend.Dockerfile --target tools  -t deadlock-tools .
ARG PYTHON=python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

FROM ${PYTHON} AS packages
WORKDIR /build
COPY backend/pyproject.toml backend/requirements.lock ./
# What pyproject.toml names, in the versions of the lock file, without the tools for tests.
RUN python -c "import tomllib; print(*tomllib.load(open('pyproject.toml', 'rb'))['project']['dependencies'], sep='\n')" > direct.txt \
 && python -m venv /venv \
 && /venv/bin/pip install --no-cache-dir --disable-pip-version-check -r direct.txt -c requirements.lock \
 && /venv/bin/pip check \
 && /venv/bin/pip uninstall --yes pip

FROM ${PYTHON} AS server
ENV PATH=/venv/bin:$PATH PYTHONUNBUFFERED=1
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin deadlock
COPY --from=packages /venv /venv
# The same folders as in the repository, because the app finds its rules beside itself.
WORKDIR /srv/deadlock/backend
COPY rules ../rules
COPY backend/app app
# Not run here. The app compares them with the tables, to notice a missing migration.
COPY backend/migrations migrations
COPY backend/scenarios scenarios
COPY backend/tests/fixtures/rules tests/fixtures/rules
RUN python -m compileall -q app
ENV PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8000
# Without the database, the answer takes some seconds longer, and planning still works.
HEALTHCHECK --interval=15s --timeout=12s --start-period=40s --retries=4 \
  CMD ["python", "-c", "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/health/ready', timeout=11)"]
# One process: the limits are counted in its memory. The access log would contain addresses.
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]

# For the operator: migrations, the role of the server, backups. Never faces visitors.
FROM server AS tools
USER root
RUN apt-get update \
 && apt-get install --yes --no-install-recommends age postgresql-client-17 \
 && rm -rf /var/lib/apt/lists/*
COPY backend/alembic.ini ./
COPY backend/ops ops
USER 10001
HEALTHCHECK NONE
CMD ["python", "-m", "app.check_production"]

# The last stage, because Render builds that one and cannot be told another. The same server, on the
# port that Render names. Its own health check asks /health/live. See docs/FREE_DEPLOYMENT.md.
FROM server AS render
HEALTHCHECK NONE
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --no-access-log --no-proxy-headers"]
