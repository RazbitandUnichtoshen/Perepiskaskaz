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

write_status() { printf '%s\n' "$1" > "$STATUS"; }

is_running() {
  [ -f "$PIDFILE" ] || return 1
  local pid args
  pid="$(cat "$PIDFILE" 2>/dev/null || true)"
  [[ "$pid" =~ ^[0-9]+$ ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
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
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
  fi
  rm -f "$PIDFILE"
}

setup_termux() {
  write_status "Подготовка Termux: установка Python, Git и Termux:API…"
  if ! command -v pkg >/dev/null 2>&1; then
    write_status "ОШИБКА: команда pkg не найдена. Нужен официальный Termux."
    return 1
  fi
  pkg install -y git python termux-api >> "$LOG" 2>&1 || {
    write_status "ОШИБКА установки пакетов. Проверь интернет и журнал."
    return 1
  }
  mkdir -p "$HOME/.termux/boot"
  cat > "$HOME/.termux/boot/start-skaz" <<'BOOT'
#!/data/data/com.termux/files/usr/bin/bash
sleep 20
bash "$HOME/Perepiskaskaz/android-manager/termux/skaz-manager.sh" start
BOOT
  chmod +x "$HOME/.termux/boot/start-skaz"
  if [ -d "$ROOT/.git" ]; then
    write_status "Termux подготовлен. Скрипт автозапуска создан. Теперь проверь .env и нажми «Обновить и перезапустить»."
  else
    write_status "Пакеты установлены, но репозиторий не найден в ~/Perepiskaskaz. Сначала клонируй туда бота."
  fi
  if command -v termux-setup-storage >/dev/null 2>&1; then
    termux-setup-storage >> "$LOG" 2>&1 || true
  fi
}

start_bot() {
  if [ ! -f "$ROOT/.env" ]; then
    write_status "ОШИБКА: не найден $ROOT/.env. Файл с ключами должен оставаться только на телефоне."
    return 1
  fi
  if [ ! -x "$PY" ]; then
    write_status "ОШИБКА: Python-окружение не готово. Нажми «Обновить и перезапустить»."
    return 1
  fi
  if is_running; then write_status "Сказ уже работает (PID $(cat "$PIDFILE"))."; return 0; fi
  cd "$ROOT" || return 1
  command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock >/dev/null 2>&1 || true
  nohup "$PY" "$ROOT/bot.py" >> "$LOG" 2>&1 </dev/null &
  echo "$!" > "$PIDFILE"
  sleep 2
  if is_running; then write_status "Сказ запущен. PID $(cat "$PIDFILE")."
  else write_status "Сказ не запустился. Причина должна быть в журнале."; return 1; fi
}

update_bot() {
  if [ ! -d "$ROOT/.git" ]; then write_status "ОШИБКА: репозиторий не найден в $ROOT."; return 1; fi
  stop_bot
  write_status "Обновление кода из GitHub…"
  git -C "$ROOT" pull --ff-only origin main >> "$LOG" 2>&1 || {
    write_status "ОШИБКА обновления GitHub. Проверь доступ к репозиторию и журнал."; return 1;
  }
  command -v python >/dev/null 2>&1 || { write_status "ОШИБКА: Python не установлен."; return 1; }
  [ -x "$PY" ] || python -m venv "$ROOT/.venv" >> "$LOG" 2>&1 || {
    write_status "ОШИБКА создания Python-окружения."; return 1;
  }
  "$PY" -m pip install --upgrade pip >> "$LOG" 2>&1
  "$PY" -m pip install -r "$ROOT/requirements.txt" >> "$LOG" 2>&1 || {
    write_status "ОШИБКА установки зависимостей. Подробности в журнале."; return 1;
  }
  start_bot
}

case "${1:-status}" in
  setup) setup_termux ;;
  start) start_bot ;;
  stop) stop_bot; write_status "Сказ остановлен." ;;
  restart) stop_bot; start_bot ;;
  update) update_bot ;;
  status)
    if is_running; then write_status "Сказ работает. PID $(cat "$PIDFILE")."
    else write_status "Сказ сейчас не запущен."; fi ;;
  logs) tail -n 250 "$LOG" ;;
  *) write_status "Неизвестная команда пульта."; exit 2 ;;
esac
