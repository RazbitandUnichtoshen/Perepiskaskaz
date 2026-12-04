#!/data/data/com.termux/files/usr/bin/bash
set -u

ROOT="$HOME/Perepiskaskaz"
PY="$ROOT/.venv/bin/python"
SHARED="$HOME/storage/shared/Download/SkazManager"
LOG="$SHARED/bot.log"
STATUS="$SHARED/status.txt"
PIDFILE="$ROOT/.skaz-bot.pid"

mkdir -p "$SHARED" "$ROOT"
touch "$LOG"

write_status() {
  printf '%s\n' "$1" > "$STATUS"
}

is_running() {
  [ -f "$PIDFILE" ] || return 1
  local pid
  pid="$(cat "$PIDFILE" 2>/dev/null || true)"
  [ -n "$pid" ] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  local args
  args="$(ps -p "$pid" -o args= 2>/dev/null || true)"
  printf '%s' "$args" | grep -Fq "$ROOT/bot.py"
}

stop_bot() {
  if is_running; then
    local pid
    pid="$(cat "$PIDFILE")"
    kill "$pid" 2>/dev/null || true
    for _ in 1 2 3 4 5; do
      kill -0 "$pid" 2>/dev/null || break
      sleep 1
    done
    kill -9 "$pid" 2>/dev/null || true
  fi
  rm -f "$PIDFILE"
}

start_bot() {
  if [ ! -f "$ROOT/.env" ]; then
    write_status "ОШИБКА: не найден $ROOT/.env. Заполни TELEGRAM_BOT_TOKEN и OPENROUTER_API_KEY в Termux."
    return 1
  fi
  if [ ! -x "$PY" ]; then
    write_status "ОШИБКА: не найдено виртуальное окружение. Нажми «Обновить и перезапустить»."
    return 1
  fi
  if is_running; then
    write_status "Сказ уже работает (PID $(cat "$PIDFILE"))."
    return 0
  fi
  cd "$ROOT" || return 1
  if command -v termux-wake-lock >/dev/null 2>&1; then termux-wake-lock >/dev/null 2>&1 || true; fi
  nohup "$PY" "$ROOT/bot.py" >> "$LOG" 2>&1 </dev/null &
  echo "$!" > "$PIDFILE"
  sleep 2
  if is_running; then
    write_status "Сказ запущен. PID $(cat "$PIDFILE")."
  else
    write_status "Сказ не запустился. Открой журнал: вероятно, там указана причина."
    return 1
  fi
}

update_bot() {
  if [ ! -d "$ROOT/.git" ]; then
    write_status "ОШИБКА: не найден Git-репозиторий в $ROOT."
    return 1
  fi
  stop_bot
  write_status "Обновление кода из GitHub…"
  if ! git -C "$ROOT" pull --ff-only origin main >> "$LOG" 2>&1; then
    write_status "ОШИБКА обновления GitHub. Подробности в журнале."
    return 1
  fi
  if ! command -v python >/dev/null 2>&1; then
    write_status "ОШИБКА: Python не установлен в Termux."
    return 1
  fi
  if [ ! -x "$PY" ]; then
    python -m venv "$ROOT/.venv" >> "$LOG" 2>&1 || {
      write_status "ОШИБКА создания Python-окружения. Смотри журнал."
      return 1
    }
  fi
  if ! "$PY" -m pip install -r "$ROOT/requirements.txt" >> "$LOG" 2>&1; then
    write_status "ОШИБКА установки зависимостей. Смотри журнал."
    return 1
  fi
  start_bot
}

case "${1:-status}" in
  start) start_bot ;;
  stop) stop_bot; write_status "Сказ остановлен." ;;
  restart) stop_bot; start_bot ;;
  update) update_bot ;;
  status)
    if is_running; then
      write_status "Сказ работает. PID $(cat "$PIDFILE")."
    else
      write_status "Сказ сейчас не запущен."
    fi
    ;;
  logs)
    tail -n 250 "$LOG"
    ;;
  *)
    write_status "Неизвестная команда пульта."
    exit 2
    ;;
esac
