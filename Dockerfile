# dont use alpine for python builds: https://pythonspeed.com/articles/alpine-docker-python/
FROM python:3.14-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1
# the Python of the image, not one uv downloads; installed packages are copied, not linked to uv's cache
ENV UV_PYTHON_DOWNLOADS=never
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app

# the dependencies first: their layer is cached until the lock file changes, not rebuilt for every change of the code
COPY README.md uv.lock pyproject.toml ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

COPY openhasp_config_manager openhasp_config_manager
RUN uv sync --locked --no-dev --no-editable --no-cache

ENV PATH="/opt/venv/bin:${PATH}"

ENTRYPOINT [ "openhasp-config-manager" ]
