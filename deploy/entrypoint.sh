#!/usr/bin/env sh
# Дожидаемся БД → накатываем миграции → готовим чекпоинтер → запускаем то, что просили.
# Отключается переменной RUN_MIGRATIONS=false (например, для второй реплики).
set -eu

if [ "${RUN_MIGRATIONS:-true}" = "true" ]; then
    echo "→ ждём PostgreSQL"
    python - <<'PY'
import time

import psycopg

from app.settings import get_settings

dsn = get_settings().db.dsn
for attempt in range(1, 61):
    try:
        with psycopg.connect(dsn, connect_timeout=2):
            print("  PostgreSQL готов")
            break
    except Exception as exc:  # noqa: BLE001
        print(f"  недоступен ({type(exc).__name__}), попытка {attempt}/60")
        time.sleep(1)
else:
    raise SystemExit("PostgreSQL не поднялся за 60 секунд")
PY

    echo "→ alembic upgrade head"
    alembic upgrade head

    echo "→ подготовка чекпоинтера"
    python -m app.cli checkpointer-setup
fi

exec "$@"
