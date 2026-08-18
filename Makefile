.DEFAULT_GOAL := help
SHELL := /bin/bash

ENV ?= dev
COMPOSE := docker compose -f compose.yaml -f compose.$(ENV).yaml

# Dev-контейнер работает от хостового пользователя, иначе файлы, которые он
# создаёт в примонтированных папках (миграции), достаются root.
export UID := $(shell id -u)
export GID := $(shell id -g)

# Локальные команды идут через uv, если он есть, иначе через ./.venv.
# NOTHING нужен, чтобы make сохранил пробел в конце: команды собираются
# склейкой — $(RUN)ruff.
NOTHING :=
ifeq ($(shell command -v uv 2>/dev/null),)
  RUN := ./.venv/bin/
else
  RUN := uv run --extra dev $(NOTHING)
endif

help: ## Показать список команд
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

# ── Docker: достаточно одного docker ────────────────────────────────────────
init: ## Первый запуск: .env + сборка + старт
	@test -f .env || cp .env.example .env
	@$(COMPOSE) build
	@$(COMPOSE) up -d
	@echo "готово → http://localhost:$${API_PORT:-8000}/docs"

up: ## Поднять сервисы (ENV=dev|prod)
	$(COMPOSE) up -d

build: ## Пересобрать образ (нужно после правки deploy/requirements*.txt)
	$(COMPOSE) build

down: ## Остановить сервисы
	$(COMPOSE) down

clean: ## Остановить и удалить данные БД
	$(COMPOSE) down -v

logs: ## Логи api
	$(COMPOSE) logs -f api

ps: ## Состояние сервисов
	$(COMPOSE) ps

sh: ## Шелл внутри контейнера api
	$(COMPOSE) exec api bash

freeze: ## Точные версии, которые встали в образ
	$(COMPOSE) exec api uv pip freeze --system

# ── Миграции ────────────────────────────────────────────────────────────────
migrate: ## Накатить миграции
	$(COMPOSE) exec api alembic upgrade head

revision: ## Новая миграция: make revision m="описание"
	$(COMPOSE) exec api alembic revision --autogenerate -m "$(m)"

# ── Проверки ────────────────────────────────────────────────────────────────
venv: ## Локальное окружение без uv (обычный pip)
	python3 -m venv .venv
	./.venv/bin/pip install -U pip
	./.venv/bin/pip install -e ".[dev]"

lint: ## ruff check + format --check
	$(RUN)ruff check app tests
	$(RUN)ruff format --check app tests

fmt: ## Отформатировать и починить, что чинится автоматически
	$(RUN)ruff check --fix app tests
	$(RUN)ruff format app tests

typecheck: ## mypy
	$(RUN)mypy

test: ## Быстрые тесты: агент и API без БД
	$(RUN)pytest -m "not integration"

test-integration: ## Тесты с PostgreSQL (сервисы должны быть подняты)
	$(COMPOSE) exec api pytest

check: lint typecheck test ## Всё сразу

# ── Агент ───────────────────────────────────────────────────────────────────
chat: ## Прогнать агента локально: make chat m="привет"
	$(RUN)python -m app.cli chat "$(m)"

graph: ## Показать структуру графа в Mermaid
	$(RUN)python -m app.cli graph

.PHONY: help init up build down clean logs ps sh freeze migrate revision \
        venv lint fmt typecheck test test-integration check chat graph
