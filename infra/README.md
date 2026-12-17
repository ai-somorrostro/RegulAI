# Infraestructura del Clúster RegulAI (Grupo 3)

Despliegue en 5 VMs Ubuntu 24.04.5 LTS con Elastic Stack `8.19.26` (TLS + autenticación + API Keys), Metricbeat, PostgreSQL y entorno Python/GPU.

### Por qué Elastic Stack `8.19.26` en lugar de `9.5.5`
- **Compatibilidad del stack y SDK:** la aplicación usa `elasticsearch>=8.19,<9` en `requirements.txt`, alineado con `vLLM`, `sentence-transformers` y los scripts de `app/tools_es.py` y `scripts/setup_history.py`, evitando *breaking changes* de la rama 9.x en autenticación, respuestas de API y sintaxis de clientes.
- **Madurez en producción (LTS de la serie 8):** `8.19.26` ofrece soporte consolidado para `dense_vector` de 1024 dimensiones (`int8_hnsw` + `cosine`), ILM, API Keys con mínimo privilegio y Logstash/Metricbeat `8.19` en Ubuntu 24.04.5 LTS.

## Inventario y Servicios

| Hostname | IP | SSH | Servicios |
|---|---|---|---|
| `g3-es-node-1` | `192.168.136.233` | `ssh g3@192.168.136.233` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-es-node-2` | `192.168.136.246` | `ssh g3@192.168.136.246` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-es-node-3` | `192.168.136.186` | `ssh g3@192.168.136.186` | Elasticsearch (`9200`, `9300`, heap `1536m`) + Metricbeat |
| `g3-logstash-kibana` | `192.168.136.195` | `ssh g3@192.168.136.195` | Kibana (`5601`) + Logstash (`8080` HTTP, `5044` Beats, `/var/log/regulai/*.jsonl`) + Metricbeat |
| `g3-gpu` | `192.168.136.227` | `ssh -p 2203 g3@192.168.136.227` | NVIDIA A800 40GB, PostgreSQL (`5432`, DBs `regulai` y `prefect`), `/opt/regulai/venv` (FastAPI, Prefect, ES, Polars, psycopg), `/etc/regulai/ca.crt` |

## Credenciales y API Keys

Las contraseñas y API Keys generadas no se suben a Git; están guardadas en local en `.env.cluster` (ignorado por `.gitignore`). El inventario sin secretos de las API Keys activas se mantiene en [`infra/api-keys.json`](./api-keys.json):

| API Key | Servicio que la usa | Índices y permisos |
|---|---|---|
| `regulai-app` (`ES_API_KEY_APP`) | FastAPI / Agente RAG (`app/tools_es.py`) | Solo lectura (`read`, `view_index_metadata`) sobre `regulai-*` |
| `regulai-chat-history` (`ES_API_KEY_HISTORY`) | FastAPI historial (`app/api.py`) | Solo inserción (`create_doc`, `auto_configure`) sobre `chat-history-*` |
| `regulai-logstash` (`ES_API_KEY_LOGSTASH`) | Logstash (`regulai.conf`, `scraping.conf`) y `notebooks/ingesta_cluster.ipynb` | Escritura y gestión (`create_index`, `write`, `read`, `manage`) sobre `regulai-*` y `logs-*` + plantillas/ILM |
| `logstash-scraping` | Pipeline de logs del scraper (`scraping-log-*`) | Escritura (`create_doc`, `create_index`, `write`, `read`) sobre `scraping-log-*`, `regulai-*`, `logs-*` |
| `regulai-metricbeat` (`ES_API_KEY_METRICBEAT`) | Metricbeat en las 5 VMs | Escritura y monitorización (`monitor`, `write`, `read`, `manage`) sobre `metricbeat-*` y `.monitoring-*` |

Además de `ES_ELASTIC_PASSWORD` (solo para administración inicial y Kibana) y `PG_USER` / `PG_PASSWORD` (`regulai` / `prefect` en `g3-gpu`).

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

---

## Pipelines de Logstash (`infra/logstash/conf.d/`)

Logstash se ejecuta en `g3-logstash-kibana` (`192.168.136.195`) con dos configuraciones principales:

1. **`regulai.conf` (carga de normativa y logs JSONL):**
   - **Entradas:** HTTP JSONL en el puerto `8080`, Beats en el `5044` y lectura continua de `/var/log/regulai/*.jsonl` usando `sincedb_path => "/var/lib/logstash/sincedb_regulai"` para recordar el último byte leído y evitar reprocesar líneas tras un reinicio.
   - **Salida dinámica e idempotente:** en la fase `filter` asigna `[@metadata][target_index]` a `logs-regulai` (si trae tag `logs` o campo `log_level`) o `regulai-articulos` en caso contrario. Si el evento incluye `chunk_id` o `id`, lo guarda en `[@metadata][doc_id]` y lo pasa como `document_id` en el `output` de Elasticsearch para evitar duplicados.

2. **`scraping.conf` (logs estructurados del scraper):**
   - **Transporte entre máquinas (`g3-gpu` → `g3-logstash-kibana`):** el scraper se ejecuta en `g3-gpu` y escribe en `logs/scraping.log`. Como Logstash corre en `g3-logstash-kibana`, ese archivo se sincroniza hacia `/var/log/regulai/scraping.log` en `g3-logstash-kibana` (mediante `rsync`/copia SSH incremental o Filebeat apuntando al puerto `5044`), donde Logstash lo lee de forma continua usando `sincedb_path => "/var/lib/logstash/sincedb_scraping"` y etiqueta `regulai_scraper`.
   - **Filtros `grok` + `kv`:** `grok` extrae la cabecera fija (`ts`, `level`, `run_id`, `source`, `municipio`, `scraper_event`, y el resto en `kv_rest`); `scraper_event` evita colisionar con el objeto interno `event.original` que genera Logstash 8 (ECS), el cual se elimina con `remove_field`. A continuación `kv` parsea los pares `clave=valor` opcionales (`url`, `status`, `bytes`, `duration_ms`, `items`, `msg`), `date` normaliza `@timestamp` y `mutate` convierte los campos numéricos a `integer`.
   - **Salida dinámica:** indexa en índices diarios `scraping-log-%{+YYYY.MM.dd}` usando `ES_API_KEY_LOGSTASH` y TLS contra los 3 nodos de Elasticsearch.

---

## Retención y plantillas (ILM y `chat-history-*`)

- **Historial del chat (`infra/elasticsearch/chat-history-template.json`):** plantilla para `chat-history-*` con `dynamic: "strict"`, `number_of_shards: 1` y `number_of_replicas: 1`, garantizando esquema fijo y tolerancia a la caída de 1 nodo.
- **Logs del scraper (`scraping-log-*`):** índices diarios con plantilla de ciclo de vida (**ILM**):
  - Fase `hot`: *rollover* automático a los `30d` o `10gb` de shard primario.
  - Fase `delete`: borrado automático a los `90d` para evitar el llenado de disco en las VMs.

---

## Consultas complejas a Elasticsearch

Las consultas `bool` (con `fuzziness` y `highlight`), agregaciones jerárquicas sobre `regulai-articulos` y métricas sobre `chat-history-*` y `scraping-log-*` están documentadas en [`infra/queries-elasticsearch.md`](./queries-elasticsearch.md).

---

## Despliegue paso a paso en las 5 VMs

1. **Instalación de paquetes Elastic (`8.19.26`) y generación de certificados TLS:**
   - Añadir el repositorio oficial APT de Elastic `8.x` e instalar `elasticsearch=8.19.26` en los 3 nodos ES, y `kibana=8.19.26`, `logstash=8.19.26` y `metricbeat=8.19.26` según la VM.
   - En `g3-es-node-1`, generar la CA y el certificado PKCS#12 para los nodos:
     ```bash
     /usr/share/elasticsearch/bin/elasticsearch-certutil ca --out /tmp/elastic-stack-ca.p12
     /usr/share/elasticsearch/bin/elasticsearch-certutil cert --ca /tmp/elastic-stack-ca.p12 --out /etc/elasticsearch/certs/elastic-certificates.p12
     /usr/share/elasticsearch/bin/elasticsearch-certutil ca --pem --out /tmp/ca.zip   # extraer ca/ca.crt
     ```
   - Distribuir `elastic-certificates.p12` a `/etc/elasticsearch/certs/` de los 3 nodos ES, y `ca.crt` a `/etc/kibana/certs/`, `/etc/logstash/certs/`, `/etc/metricbeat/certs/` y `/etc/regulai/ca.crt` (`g3-gpu`).
2. **Clúster Elasticsearch (`g3-es-node-1`, `g3-es-node-2`, `g3-es-node-3`):**
   - Copiar `infra/es-node-<n>/elasticsearch.yml` (con `node.roles: [ master, data, ingest ]`) y `jvm.options.d/heap.options` (`1536m`) en `/etc/elasticsearch/`.
   - Arrancar `sudo systemctl enable --now elasticsearch` y fijar contraseñas con `elasticsearch-reset-password`. Al tener 3 nodos elegibles como maestro, el clúster mantiene quórum con 2 nodos activos.
3. **Plantillas, políticas ILM y API Keys:**
   - Aplicar las políticas ILM (`infra/elasticsearch/ilm/*.json`) y plantillas (`infra/elasticsearch/templates/*.json` y `chat-history-template.json`) siguiendo [`infra/elasticsearch/README.md`](./elasticsearch/README.md).
   - Ejecutar `/opt/regulai/venv/bin/python -m scripts.setup_history` en `g3-gpu` para inicializar `chat-history-000001` (`chat-history-write`) y generar `ES_API_KEY_HISTORY`.
4. **Logstash, Kibana y Metricbeat (`g3-logstash-kibana` y las 5 VMs):**
   - Copiar `infra/kibana/kibana.yml` en `/etc/kibana/`, `infra/logstash/conf.d/*.conf` en `/etc/logstash/conf.d/` y `infra/metricbeat/metricbeat.yml` + `infra/metricbeat/modules.d/*.yml` en `/etc/metricbeat/` de las 5 VMs.
   - Arrancar `kibana`, `logstash` y `metricbeat` (`sudo systemctl enable --now ...`), importar `infra/kibana/regulai_kibana_dashboards.ndjson` y las reglas de `infra/kibana/regulai_alertas.json`.
5. **Nodo GPU y aplicación (`g3-gpu`):**
   - Configurar PostgreSQL (`5432`, bases `regulai` y `prefect`), `.env.cluster` y `/etc/regulai/ca.crt`.
   - Levantar vLLM (`:8000`) y FastAPI (`:8088`) con `scripts/abrir.sh` o `docker compose up -d --build`.
