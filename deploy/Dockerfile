# Два таргета: prod и dev. Разница — только dev-зависимости и команда запуска.
#   docker build --target prod   # рантайм
#   docker build --target dev    # + ruff/mypy/pytest, uvicorn --reload
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/srv \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_SYSTEM_PYTHON=1

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /srv

RUN groupadd --system app && useradd --system --gid app --home-dir /srv app

# ── Зависимости рантайма: слой пересобирается только при правке requirements ──
FROM base AS deps

COPY deploy/requirements.txt /tmp/requirements.txt
RUN uv pip install --system --no-cache -r /tmp/requirements.txt

# ── То же плюс инструменты разработки ───────────────────────────────────────
FROM deps AS deps-dev

COPY deploy/requirements-dev.txt /tmp/requirements-dev.txt
RUN uv pip install --system --no-cache -r /tmp/requirements-dev.txt

# ── Продакшен: код внутри образа, никаких монтирований ──────────────────────
FROM deps AS prod

COPY --chown=app:app . /srv
RUN chmod +x /srv/deploy/entrypoint.sh
USER app

EXPOSE 8000
ENTRYPOINT ["/srv/deploy/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ── Разработка: код тот же, но поверх него compose монтирует рабочую копию ──
FROM deps-dev AS dev

COPY --chown=app:app . /srv
RUN chmod +x /srv/deploy/entrypoint.sh
# Контейнер запускается от UID хоста (см. compose.dev.yaml), а /srv принадлежит
# app — без этого pytest и ruff не создадут в нём свои кэши.
RUN chmod a+rwx /srv
USER app

EXPOSE 8000
ENTRYPOINT ["/srv/deploy/entrypoint.sh"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--reload", "--reload-dir", "/srv/app"]
