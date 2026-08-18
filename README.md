# LangGraph Production Starter

Скелет сервиса на **FastAPI + LangGraph + PostgreSQL** с расчётом на продакшен,
но без лишнего. Запускается двумя командами и **работает без единого API-ключа** —
модель по умолчанию фейковая.

```
FastAPI ──► services ──► LangGraph ──► модель (fake | Anthropic)
   │                         │
   │                         └─► checkpointer (PostgreSQL) — история диалога
   └─► SQLAlchemy ──────────────► threads, documents (pgvector)
```

## Быстрый старт

```bash
make init          # .env + сборка + запуск
curl localhost:8000/healthz
open http://localhost:8000/docs
```

Обычный ответ:

```bash
curl -s localhost:8000/v1/chat \
  -H 'content-type: application/json' \
  -d '{"message":"привет"}' | jq
# {"thread_id": "…", "content": "Привет! Это фейковая модель…"}
```

Стрим по токенам (SSE):

```bash
curl -N localhost:8000/v1/chat/stream \
  -H 'content-type: application/json' \
  -d '{"message":"привет"}'

# event: node
# data: {"node": "prepare"}
# event: token
# data: {"text": "Привет!"}
# ...
# event: done
# data: {"thread_id": "…"}
```

История диалога (читается прямо из чекпоинтера):

```bash
curl -s localhost:8000/v1/threads/<thread_id> | jq
```

## Без Docker

```bash
make venv                    # обычный python3 -m venv + pip
make chat m="привет"         # прогон агента: ни HTTP, ни БД не нужны
make test                    # быстрые тесты
```

Если установлен [uv](https://docs.astral.sh/uv/) — `make` сам будет использовать его
вместо `.venv`.

## Что внутри

| Файл | Зачем |
|---|---|
| `app/settings.py` | **Единственный** источник конфигурации. Читается один раз при старте |
| `app/agent/graph.py` | Весь граф: две ноды, рёбра, компиляция — 40 строк |
| `app/agent/state.py` | Состояние графа |
| `app/agent/checkpointer.py` | Выбор `memory` / `postgres` |
| `app/llm.py` | Единственное место создания модели |
| `app/services/chat.py` | Единственная точка вызова графа (обычная и стриминговая) |
| `app/sse.py` | Формат SSE-событий |
| `app/api/` | Эндпоинты |
| `app/deps.py` | Зависимости FastAPI, включая `Principal` (арендатор) |
| `app/observability.py` | Трейсинг в Langfuse: включается ключами в `.env` |
| `deploy/` | `Dockerfile` (таргеты `prod` / `dev`), `requirements*.txt`, `entrypoint.sh` |

17 Python-файлов. Каждый открывается и понятен за минуту.

## Зависимости

Один список версий на всё — `deploy/requirements.txt` (рантайм) и
`deploy/requirements-dev.txt` (только ruff/mypy/pytest). Из них собирается образ,
их же читает `pyproject.toml` (`dynamic = ["dependencies", ...]`), поэтому
`pip install -e ".[dev]"` ставит ровно то же самое.

```bash
make build            # пересобрать образ после правки requirements
make freeze           # какие версии реально встали в образ
```

Комментарий в этих файлах должен быть на отдельной строке, а `-r` и флаги pip
использовать нельзя: setuptools парсит строки как требования.

## Разработка с автоперезагрузкой

`make up` (ENV=dev по умолчанию) монтирует рабочую копию в контейнер:

| С хоста | В контейнере |
|---|---|
| `./app` | `/srv/app` — за ней и следит `uvicorn --reload` |
| `./alembic` | `/srv/alembic` |
| `./tests` | `/srv/tests` |
| `./alembic.ini`, `./pyproject.toml` | только чтение |

Правка в `app/` подхватывается сразу — ни `make build`, ни `make up` повторно
не нужны, в логах видно `Reloading...`. Пересобирать образ нужно только при
изменении `deploy/requirements*.txt`.

Контейнер в dev-режиме работает от UID хоста (`make` подставляет его сам) —
иначе `make revision` создавал бы файлы миграций от root.

## Конфигурация

Всё через `.env` (см. `.env.example`). Вложенные секции — двойное подчёркивание:

| Переменная | По умолчанию | Смысл |
|---|---|---|
| `LLM__PROVIDER` | `fake` | `fake` — заглушка из `langchain_core`, ключи не нужны; `anthropic` — настоящая модель |
| `LLM__MODEL` | `claude-opus-5` | Модель для профиля `default` |
| `LLM__FAST_MODEL` | `claude-haiku-4-5` | Модель для профиля `fast` (роутинг, классификация) |
| `AGENT__CHECKPOINTER` | `postgres` | `memory` — состояние в процессе, `postgres` — переживает рестарт |
| `AGENT__HISTORY_LIMIT` | `20` | Сколько сообщений уходит в модель |
| `API_TOKEN` | пусто | Пусто = авторизация выключена. В prod задать обязательно |
| `DB__DSN` | — | Строка подключения к PostgreSQL |
| `OBS__LANGFUSE_*` | пусто | Оба ключа заданы = трейсинг в Langfuse включён |

Включить настоящую модель:

```bash
LLM__PROVIDER=anthropic
LLM__API_KEY=sk-ant-...
```

Включить трейсинг:

```bash
OBS__LANGFUSE_PUBLIC_KEY=pk-lf-...
OBS__LANGFUSE_SECRET_KEY=sk-lf-...
OBS__LANGFUSE_HOST=https://cloud.langfuse.com
```

Больше делать ничего не нужно: коллбэк уже уезжает в каждый вызов графа
(`app/services/chat.py` → `app/observability.py`), а `thread_id` и арендатор
приезжают в трейс как session и user. Без ключей `langfuse` даже не
импортируется.

> `temperature` в настройках сознательно нет: Claude Opus 5 и Sonnet 5 отклоняют
> этот параметр с ошибкой 400. Поведение задаётся системным промптом
> (`app/agent/prompts/system.md`).

## Как это работает

**Граф.** `START → prepare → respond → END`. `prepare` собирает вход для модели
(системный промпт + окно истории) в поле `model_input`, `respond` вызывает модель
и кладёт ответ в `messages`. Системный промпт живёт отдельно от истории — иначе
он копился бы в чекпоинтере с каждым ходом.

**Стриминг.** `graph.astream(stream_mode=["updates", "messages"])`: `updates` даёт
переходы между нодами, `messages` — токены модели. Ноде для этого ничего делать не
нужно, LangGraph снимает токены с коллбэков сам. Наружу — SSE через `sse-starlette`,
он же делает heartbeat и ловит обрыв соединения.

**Состояние.** История диалога лежит в чекпоинтере LangGraph, в **отдельной схеме**
PostgreSQL (`langgraph`) — она подставляется через `search_path` в строке подключения.
Alembic работает только со схемой `public` и этих таблиц не видит, поэтому
автогенерация никогда не предложит их удалить.

**Арендатор.** `tenant_id` протянут через модель данных с первого дня, хотя сервис
пока одноарендный. Причина: таблицами чекпоинтера владеет LangGraph, колонку туда
не добавить — связь «диалог → арендатор» держим в своей таблице `threads` и
проверяем ДО обращения к графу. Добавить `tenant_id` в векторный индекс задним
числом = перестройка индекса на живых данных.

## Команды

```
make init             первый запуск: .env + сборка + старт
make up / down        поднять / остановить (ENV=dev|prod)
make logs / ps / sh   логи / состояние / шелл в контейнере
make clean            остановить и снести данные БД

make migrate          alembic upgrade head
make revision m="..." новая миграция

make test             быстрые тесты (агент + /healthz), БД не нужна
make test-integration тесты с PostgreSQL (сервисы должны быть подняты)
make lint / fmt       ruff
make typecheck        mypy
make check            всё сразу

make chat m="привет"  прогнать агента в консоли
make graph            структура графа в Mermaid
make build            пересобрать образ
make freeze           версии, которые встали в образ
```

Прод: `make up ENV=prod` — без монтирования кода и reload, порт публикуется
только на `127.0.0.1` (наружу должен смотреть reverse proxy).

## Тесты

Два уровня, намеренно:

- `make test` — агент с фейковой моделью и чекпоинтером в памяти + `/healthz`.
  Ни PostgreSQL, ни сети. Секунды.
- `make test-integration` — реальный HTTP поверх поднятого стека.

## Куда что добавлять дальше

Заложено так, чтобы расширение не двигало существующие файлы:

| Что | Куда |
|---|---|
| Инструменты агента | `app/agent/tools/`, регистрация в `graph.py` |
| Больше нод | `app/agent/nodes/` (когда в `graph.py` станет тесно) |
| Несколько агентов | `app/agent/graphs/` + реестр в `deps.py` |
| RAG | нода в графе + поиск по `documents`; таблица и pgvector-индекс уже созданы |
| Self-hosted Langfuse | сам трейсинг уже работает (нужны только ключи, см. ниже); поднимать свой инстанс — `compose.observability.yaml`. Учти: self-hosted Langfuse — это 6 контейнеров (web, worker, clickhouse, minio, redis, postgres) |
| Celery + Redis | `app/worker/` + `compose.worker.yaml`. Слой `services/` уже полностью async — в таске вызов оборачивается мостом в долгоживущий event loop |

### Про Celery, если дойдёт до фона

У Celery (5.6) **нет** asyncio-пула: доступны `prefork`, `eventlet`, `gevent`,
`solo`, `threads`. Рабочая схема — штатный `prefork` плюс один долгоживущий event
loop на процесс, поднимаемый в `worker_process_init` (после fork!), а таски кидают
в него корутины через `run_coroutine_threadsafe`. `asyncio.run()` внутри таски
ломает пулы соединений и таймауты; `gevent`/`eventlet` конфликтуют с `psycopg`.

Разделение ответственности: **LangGraph владеет состоянием диалога** (чекпоинтер,
resume, human-in-the-loop), **Celery — всем, что вне графа** (индексация, батчи,
вебхуки, cron). Запускать граф «через Celery» по умолчанию не надо — получатся
два независимых механизма состояния, расходящихся на ретраях.

## Стек

Python 3.12 · FastAPI · LangGraph · LangChain · Langfuse · PostgreSQL 17 + pgvector ·
SQLAlchemy 2 · Alembic · psycopg3 · structlog · uv · ruff · mypy · pytest
