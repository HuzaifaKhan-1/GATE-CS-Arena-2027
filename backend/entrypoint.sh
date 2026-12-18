#!/bin/sh
set -e

if [ -d "/data" ] && [ -w "/data" ]; then
  if [ ! -f "/data/gate_arena.db" ] && [ -f "/app/gate_arena.db" ]; then
    cp /app/gate_arena.db /data/gate_arena.db
  fi
  if [ ! -d "/data/media/imports" ] && [ -d "/app/media" ]; then
    mkdir -p /data/media
    cp -rn /app/media/. /data/media/
  fi
  export DATABASE_URL="${DATABASE_URL:-sqlite:////data/gate_arena.db}"
  export MEDIA_DIR="${MEDIA_DIR:-/data/media}"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
