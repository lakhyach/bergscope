FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 PIP_ROOT_USER_ACTION=ignore
WORKDIR /app
RUN adduser --disabled-password --gecos "" --uid 10001 ledger
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openssl && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml ./
RUN --mount=type=cache,target=/root/.cache/pip python -c "import subprocess,sys,tomllib; p=tomllib.load(open('pyproject.toml','rb'))['project']; subprocess.check_call([sys.executable,'-m','pip','install',*p['dependencies'],*p['optional-dependencies']['server']])"
COPY services services
COPY LICENSE ./
RUN --mount=type=cache,target=/root/.cache/pip pip install --no-deps .
USER ledger
EXPOSE 8000
CMD ["uvicorn", "iceberg_ledger.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
