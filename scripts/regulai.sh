#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="/opt/regulai/venv/bin/python"
VLLM_LOG="/tmp/regulai_vllm.log"
API_LOG="/tmp/regulai_api.log"

is_listening() {
  /usr/sbin/ss -tln 2>/dev/null | grep -q ":$1 " || ss -tln 2>/dev/null | grep -q ":$1 "
}

start_all() {
  cd "$ROOT_DIR"

  if is_listening 8000; then
    echo "vLLM ya está activo en :8000 (no se abre otro)."
  else
    echo "Arrancando vLLM en :8000..."
    nohup "$PY" -m scripts.serve_vllm > "$VLLM_LOG" 2>&1 < /dev/null &
    for _ in $(seq 1 90); do
      if curl -sf http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
        echo "vLLM listo."
        break
      fi
      sleep 2
    done
  fi

  if is_listening 8088; then
    echo "API + Web ya está activa en :8088 (no se abre otra)."
  else
    echo "Arrancando API + Web en :8088..."
    nohup "$PY" -m uvicorn app.api:app --host 127.0.0.1 --port 8088 > "$API_LOG" 2>&1 < /dev/null &
    for _ in $(seq 1 15); do
      if curl -sf http://127.0.0.1:8088/health >/dev/null 2>&1; then
        echo "API + Web lista."
        break
      fi
      sleep 1
    done
  fi

  status_all
}

stop_all() {
  pkill -f "uvicorn app.api:app" 2>/dev/null && echo "API + Web detenida." || echo "API + Web no estaba activa."
  pkill -f "scripts.serve_vllm" 2>/dev/null && echo "vLLM detenido." || echo "vLLM no estaba activo."
}

status_all() {
  if is_listening 8000; then echo "vLLM (:8000): ACTIVO"; else echo "vLLM (:8000): APAGADO"; fi
  if is_listening 8088; then echo "API/Web (:8088): ACTIVO"; else echo "API/Web (:8088): APAGADO"; fi
  curl -s http://127.0.0.1:8088/health 2>/dev/null || true
  echo ""
}

case "${1:-status}" in
  start)  start_all ;;
  stop)   stop_all ;;
  status) status_all ;;
  logs)   tail -n 30 "$VLLM_LOG" "$API_LOG" 2>/dev/null || true ;;
  *)      echo "Uso: $0 {start|stop|status|logs}"; exit 1 ;;
esac
