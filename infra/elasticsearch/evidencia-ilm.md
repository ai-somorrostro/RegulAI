# Evidencia de funcionamiento de ILM (`_ilm/explain`)

Prueba ejecutada el 17/12/2026 contra el clúster `regulai-g3` tras separar políticas y plantillas:

## 1. `GET /chat-history-000001/_ilm/explain` (con rollover + alias `chat-history-write`)

```json
{
  "indices": {
    "chat-history-000001": {
      "index": "chat-history-000001",
      "managed": true,
      "policy": "regulai-chat-history-ilm",
      "phase": "hot",
      "action": "rollover",
      "step": "check-rollover-ready",
      "phase_execution": {
        "policy": "regulai-chat-history-ilm",
        "phase_definition": {
          "min_age": "0ms",
          "actions": {
            "rollover": {
              "max_age": "30d",
              "max_primary_shard_docs": 200000000,
              "min_docs": 1,
              "max_primary_shard_size": "5gb"
            }
          }
        },
        "version": 1
      },
      "skip": false
    }
  }
}
```

## 2. `GET /scraping-log-2026.12.09/_ilm/explain` (índice diario sin rollover, retención 90d)

```json
{
  "indices": {
    "scraping-log-2026.12.09": {
      "index": "scraping-log-2026.12.09",
      "managed": true,
      "policy": "regulai-scraping-ilm",
      "time_since_index_creation": "6.87d",
      "skip": false
    }
  }
}
```
