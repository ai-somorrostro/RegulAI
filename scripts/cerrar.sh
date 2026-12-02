#!/usr/bin/env bash
set -euo pipefail

pkill -f "uvicorn app.api:app" 2>/dev/null && echo "API + Web detenida." || echo "API + Web no estaba activa."
pkill -f "scripts.serve_vllm" 2>/dev/null && echo "vLLM detenido." || echo "vLLM no estaba activo."
