# Infraestructura del Clúster RegulAI (Grupo 3)

Despliegue en 5 VMs Ubuntu 24.04.5 LTS con Elastic Stack `8.19.26` (TLS + autenticación + API Keys), Metricbeat, PostgreSQL y entorno Python/GPU.

## Inventario y Servicios

| Hostname | IP | SSH | Servicios |
|---|---|---|---|
| `g3-es-node-1` | `192.168.136.233` | `ssh g3@192.168.136.233` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-es-node-2` | `192.168.136.246` | `ssh g3@192.168.136.246` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-es-node-3` | `192.168.136.186` | `ssh g3@192.168.136.186` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-logstash-kibana` | `192.168.136.195` | `ssh g3@192.168.136.195` | Kibana (`5601`) + Logstash (`8080` HTTP, `5044` Beats, `/var/log/regulai/*.jsonl`) + Metricbeat |
| `g3-gpu` | `192.168.136.227` | `ssh -p 2203 g3@192.168.136.227` | NVIDIA A800 40GB, PostgreSQL (`5432`, DBs `regulai` y `prefect`), `/opt/regulai/venv` (FastAPI, Prefect, ES, Polars, psycopg), `/etc/regulai/ca.crt` |

## Credenciales y API Keys

Las contraseñas y API Keys generadas no se suben a Git; están guardadas en local en `.env.cluster` (ignorado por `.gitignore`):
- `ES_ELASTIC_PASSWORD` (usuario `elastic` para Kibana / administración)
- `ES_API_KEY_LOGSTASH` (escritura en `regulai-*` y `logs-*`)
- `ES_API_KEY_APP` (solo lectura en `regulai-*` para FastAPI / RAG)
- `ES_API_KEY_METRICBEAT`
- `PG_USER` / `PG_PASSWORD` (`regulai` / `prefect` en `g3-gpu`)

| API Key (variable) | Rol / Propósito | Índices permitidos | Privilegios |
|---|---|---|---|
| `ES_API_KEY_APP` | Lectura RAG (FastAPI) | `regulai-*` | `read`, `view_index_metadata` |
| `ES_API_KEY_HISTORY` | Historial del chatbot | `chat-history-*` | `create_doc`, `auto_configure` |
| `ES_API_KEY_LOGSTASH` | Ingesta Logstash / scripts | `regulai-*`, `logs-*`, `scraping-log-*` | `create_doc`, `write`, `auto_configure` |
| `ES_API_KEY_METRICBEAT` | Métricas de las VMs | `metricbeat-*` | `write`, `create_doc`, `auto_configure` |

## Ingesta hacia Logstash (`g3-logstash-kibana:192.168.136.195`)

- **HTTP JSONL (puerto `8080`):** enviar eventos JSON/JSONL a `http://192.168.136.195:8080`. Si incluyen campo `id`, Logstash lo usa como `document_id` en Elasticsearch para evitar duplicados.
- **Ficheros `.jsonl`:** copiar archivos `.jsonl` a `/var/log/regulai/` en `g3-logstash-kibana`.
- **Índices:** `regulai-articulos` (artículos normativos) y `logs-regulai` (si el evento tiene tag `logs` o campo `log_level`).

## Perfiles Git en `g3-gpu`

En `g3-gpu` (usuario compartido `g3`) están configurados los alias:
- `git quien-soy`
- `git soy-alfred`
- `git soy-ane`
- `git soy-alvaro`

*(Recomendado actualizar los correos de cada alias en `~/.gitconfig` de `g3-gpu` con los correos reales de GitHub).*

## Consultas complejas a Elasticsearch

1. **¿Qué artículos vigentes de Bilbao sobre antenas mencionan fachadas o impacto visual (tolerando erratas y resaltando fragmentos)?** (`bool` + `fuzziness` + `highlight`)
```json
GET regulai-articulos/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "texto": { "query": "antenas fachadas", "fuzziness": "AUTO" } } }
      ],
      "filter": [
        { "term": { "municipio": "bilbao" } },
        { "term": { "ambito": "antenas" } }
      ],
      "should": [
        { "match_phrase": { "texto": { "query": "impacto visual", "slop": 2 } } }
      ],
      "must_not": [
        { "term": { "vigencia": "derogada" } }
      ]
    }
  },
  "highlight": { "fields": { "texto": {} } }
}
```

2. **¿Cuántos artículos hay por municipio y, dentro de cada municipio, por ámbito y vigencia?** (agregación + sub-agregaciones)
```json
GET regulai-articulos/_search
{
  "size": 0,
  "aggs": {
    "por_municipio": {
      "terms": { "field": "municipio", "size": 10 },
      "aggs": {
        "por_ambito": {
          "terms": { "field": "ambito", "size": 10 },
          "aggs": {
            "por_vigencia": { "terms": { "field": "vigencia", "size": 5 } }
          }
        }
      }
    }
  }
}
```

3. **¿Cuántas consultas al chatbot se han hecho por día, cuál es su latencia media y cómo se reparten por estado?** (`chat-history-*`)
```json
GET chat-history-*/_search
{
  "size": 0,
  "aggs": {
    "por_dia": {
      "date_histogram": { "field": "@timestamp", "calendar_interval": "day" },
      "aggs": {
        "latencia_media_ms": { "avg": { "field": "latencia_ms" } },
        "por_estado": { "terms": { "field": "estado", "size": 5 } }
      }
    }
  }
}
```
