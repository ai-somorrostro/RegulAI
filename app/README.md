# Aplicación RegulAI

Asistente RAG agéntico sobre normativa municipal de Bizkaia.

## Arquitectura rápida

- **Elasticsearch y PostgreSQL:** corren en el clúster (siempre activos).
- **`g3-gpu` (`/opt/regulai/venv`):** ejecuta los **2 únicos procesos** de la aplicación:
  1. `vLLM` en `127.0.0.1:8000` (`Qwen/Qwen3.5-35B-A3B-GPTQ-Int4`).
  2. `FastAPI` (API REST + Chat Web) en `127.0.0.1:8088`.

## Ficheros principales

- [config.py](config.py): configuración desde `.env.cluster` y clientes de ES, PostgreSQL y vLLM.
- [tools_es.py](tools_es.py): búsqueda híbrida BM25 + kNN (RRF), escalado jerárquico (`municipal → foral → autonómico → estatal`), comparación, estadísticas y catálogo SQL.
- [agent.py](agent.py): bucle del agente RAG (máx. 4 pasos, validación Pydantic, citas `[F1]`).
- [api.py](api.py) + [index.html](index.html): API REST (`/preguntar`, `/comparar`, `/health`, `/docs`), historial en `chat-history-YYYY.MM.dd` y chat web en `/`.

## Puesta en marcha en `g3-gpu`

1. Completar `.env.cluster` desde [../.env.cluster.example](../.env.cluster.example).
2. Solo la primera vez, crear plantilla de historial y API key limitada:
   ```bash
   /opt/regulai/venv/bin/python -m scripts.setup_history
   ```
3. Arrancar `vLLM` (terminal 1):
   ```bash
   /opt/regulai/venv/bin/python -m scripts.serve_vllm
   ```
4. Arrancar API + Web (terminal 2):
   ```bash
   /opt/regulai/venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port 8088
   ```
5. Desde tu PC Windows, abrir túnel SSH y entrar en `http://127.0.0.1:8088/`:
   ```powershell
   ssh -i $HOME\.ssh\id_ed25519 -p 2203 -L 8088:127.0.0.1:8088 g3@192.168.136.227
   ```
