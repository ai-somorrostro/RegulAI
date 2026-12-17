#!/usr/bin/env bash
set -euo pipefail

pkill -f "uvicorn app.api:app" 2>/dev/null && echo "API + Web detenida." || echo "API + Web no estaba activa."
pkill -f "vllm\.entrypoints\.openai\.api_server.*--port 8001" 2>/dev/null && echo "VLM detenido." || echo "VLM no estaba activo."
pkill -f "vllm\.entrypoints\.openai\.api_server.*--port 8000" 2>/dev/null && echo "vLLM detenido." || echo "vLLM no estaba activo."
