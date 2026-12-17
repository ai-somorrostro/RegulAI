#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="/opt/regulai/venv/bin/python"
VLLM_LOG="/tmp/regulai_vllm.log"
VLM_LOG="/tmp/regulai_vlm.log"
API_LOG="/tmp/regulai_api.log"

is_listening() {
  /usr/sbin/ss -tln 2>/dev/null | grep -q ":$1 " || ss -tln 2>/dev/null | grep -q ":$1 "
}

cd "$ROOT_DIR"

if is_listening 8000; then
  echo "vLLM ya está activo en :8000 (no se abre otro)."
else
  echo "Arrancando vLLM en :8000..."
  nohup "$PY" -m scripts.serve_vllm > "$VLLM_LOG" 2>&1 < /dev/null &
  for _ in $(seq 1 240); do
    if curl -sf http://127.0.0.1:8000/v1/models >/dev/null 2>&1; then
      echo "vLLM listo."
      break
    fi
    sleep 2
  done
fi

if is_listening 8001; then
  echo "VLM ya está activo en :8001 (no se abre otro)."
else
  echo "Arrancando VLM en :8001..."
  nohup "$PY" -m scripts.serve_vlm > "$VLM_LOG" 2>&1 < /dev/null &
  for _ in $(seq 1 200); do
    if curl -sf http://127.0.0.1:8001/v1/models >/dev/null 2>&1; then
      echo "VLM listo."
      break
    fi
    sleep 2
  done
fi

if is_listening 8088; then
  echo "API + Web ya está activa en :8088 (no se abre otra)."
else
  echo "Arrancando API + Web en :8088..."
  nohup "$PY" -m uvicorn app.api:app --host "${API_HOST:-0.0.0.0}" --port 8088 > "$API_LOG" 2>&1 < /dev/null &
  for _ in $(seq 1 15); do
    if curl -sf http://127.0.0.1:8088/health >/dev/null 2>&1; then
      echo "API + Web lista."
      break
    fi
    sleep 1
  done
fi

is_listening 8000 && echo "vLLM (:8000): ACTIVO" || echo "vLLM (:8000): APAGADO"
is_listening 8001 && echo "VLM  (:8001): ACTIVO" || echo "VLM  (:8001): APAGADO"
is_listening 8088 && echo "API/Web (:8088): ACTIVO" || echo "API/Web (:8088): APAGADO"
curl -s http://127.0.0.1:8088/health 2>/dev/null || true
echo ""
