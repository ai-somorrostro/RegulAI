# RegulAI

Asistente RAG agéntico y 100 % local sobre normativa urbanística y de actividades para **Bilbao, Barakaldo, Portugalete, Basauri y Muskiz** (y marco foral, autonómico y estatal), desplegado sobre Elasticsearch, PostgreSQL, vLLM, Prefect, Kafka y Docker.

---

## Arquitectura del sistema

```text
[Fuentes web / BOPV / COTPV / Geodatos]
        │
        ▼
  scraper/ (Prefect + cortesía robots.txt + state.db SHA-256/ETag)
        │
        ├──► Kafka (regulai.novedades + outbox SQLite) ──► kafka_consumer.py (Polars) ──► PostgreSQL (novedades_scraping)
        │
        └──► logs/scraping.log ──► Logstash (Grok + kv) ──► Elasticsearch (scraping-log-*)

[PDFs data/raw/ + catalogo.csv]
        │
        ▼
  notebooks/limpieza_datos.ipynb (PyMuPDF + Polars) ──► data/clean/_all_normas.jsonl
        │
        ▼
  notebooks/ingesta_cluster.ipynb ──┬──► Elasticsearch (regulai-articulos, 3 nodos + réplica)
                                    └──► PostgreSQL (normas, articulos)

[Usuario / Chat Web (:8088)]
        │
        ▼
  FastAPI (app/api.py) ──► Agente RAG (app/agent.py, máx. 4 pasos)
                                ├──► Elasticsearch (búsqueda híbrida BM25 + kNN RRF)
                                ├──► PostgreSQL (catálogo y estadísticas SQL)
                                ├──► vLLM (:8000, Qwen3.5-35B-A3B-GPTQ-Int4)
                                └──► Historial en Elasticsearch (chat-history-*)
```

---

## Modelos de IA utilizados

| Componente | Modelo | Despliegue / Uso |
|---|---|---|
| **LLM (Agente y generación)** | `Qwen/Qwen3.5-35B-A3B-GPTQ-Int4` | Servido en local con **vLLM** (`http://localhost:8000/v1`, GPU NVIDIA A800 40 GB). |
| **Embeddings (búsqueda semántica)** | `intfloat/multilingual-e5-large-instruct` | Indexación y consulta vectorial (`kNN`) en Elasticsearch combinada con `BM25` mediante **RRF**. |

---

## Servicios, puertos y documentación

### Servicios del clúster
- **API REST y Chat Web (FastAPI):** `http://localhost:8088` (documentación OpenAPI en `/docs`, estado en `/health`).
- **vLLM (OpenAI-compatible API):** `http://localhost:8000/v1` (arranque en `g3-gpu` con `scripts/abrir.sh`).
- **Elasticsearch (3 nodos, TLS):** `https://192.168.136.233:9200`, `https://192.168.136.246:9200`, `https://192.168.136.186:9200`.
- **PostgreSQL (`regulai` / `prefect`):** `192.168.136.227:5432`.
- **Kibana / Logstash:** `192.168.136.195:5601` (Kibana) y `192.168.136.195:8080` / `5044` (Logstash).

### Documentación y módulos del repositorio
- **Documentos de entrega (`docs/`):**
  - [MIA_RegulAI.docx](./docs/MIA_RegulAI.docx) — Diseño del sistema, evaluación experimental, privacidad, sesgos e IA responsable.
  - [SBD_Pipeline_RegulAI.docx](./docs/SBD_Pipeline_RegulAI.docx) — Pipeline de adquisición continua, Prefect, Kafka e idempotencia.
  - [SBD_PostgreSQL_RegulAI.docx](./docs/SBD_PostgreSQL_RegulAI.docx) — Modelo relacional y consultas en PostgreSQL.
  - [Presentacion_RegulAI.pptx](./docs/Presentacion_RegulAI.pptx) — Presentación comercial y técnica del proyecto.
- **Guías técnicas:**
  - [infra/README.md](./infra/README.md) — Topología de las 5 VMs, API Keys, pipelines de Logstash, instalación, certificados TLS y despliegue (`8.19.26`).
  - [infra/elasticsearch/README.md](./infra/elasticsearch/README.md) — Políticas ILM y plantillas de Elasticsearch separadas ([evidencia-ilm.md](./infra/elasticsearch/evidencia-ilm.md)).
  - [infra/PRUEBA_REDUNDANCIA_Y_ALERTAS.md](./infra/PRUEBA_REDUNDANCIA_Y_ALERTAS.md) — Evidencias de redundancia, Metricbeat en 5 VMs y alertas ([regulai_alertas.json](./infra/kibana/regulai_alertas.json)).
  - [infra/queries-elasticsearch.md](./infra/queries-elasticsearch.md) — Consultas complejas (`bool`, `fuzziness`, `highlight`, agregaciones).
  - [scraper/README.md](./scraper/README.md) — Scraper cortés, Prefect, Kafka/outbox, acceso a PostgreSQL (`psql`) y limpieza.
- **Notebooks principales:**
  - [notebooks/limpieza_datos.ipynb](./notebooks/limpieza_datos.ipynb) — Extracción, limpieza y chunking por artículo (`PDF → JSONL`).
  - [notebooks/ingesta_cluster.ipynb](./notebooks/ingesta_cluster.ipynb) — Carga en Elasticsearch y PostgreSQL.
  - [notebooks/evaluacion_rag.ipynb](./notebooks/evaluacion_rag.ipynb) — Batería de 18 preguntas y prueba contrafactual de sesgo de género.

---

## Despliegue con Docker Compose y conexión de servicios

`docker-compose.yml` define dos servicios conectados al clúster mediante `.env.cluster`:
- **`app` (`regulai-app`, puerto `8088`):** carga `.env.cluster` y monta `/etc/regulai/ca.crt` en modo solo lectura para conectar por HTTPS/TLS con los 3 nodos de **Elasticsearch** (`ES_HOSTS`), por TCP con **PostgreSQL** (`PG_HOST:5432`) y por HTTP con **vLLM** (`VLLM_BASE_URL`).
- **`scraper` (`regulai-scraper`, perfil `ingesta`):** monta `./scraper:/app/scraper` (conservando `scraper/state.db` entre ejecuciones) y usa `.env.cluster` para publicar novedades en **Kafka** (`KAFKA_BOOTSTRAP`, `KAFKA_TOPIC`).

1. Copiar la plantilla de variables de entorno y rellenar las credenciales:
   ```bash
   cp .env.cluster.example .env.cluster
   ```
2. Levantar la API y el chatbot web:
   ```bash
   docker compose up -d --build
   ```
   La aplicación quedará disponible en `http://localhost:8088` (y la documentación OpenAPI en `/docs`).
3. *(Opcional)* Ejecutar el scraper bajo demanda:
   ```bash
   docker compose --profile ingesta run --rm scraper
   ```
4. Parar los contenedores:
   ```bash
   docker compose down
   ```

---

## Ejemplo de respuesta y traza de `POST /preguntar`

Petición:
```json
POST /preguntar
{
  "pregunta": "¿Qué regula la ordenanza de antenas de Bilbao?",
  "municipio": "bilbao",
  "ambito": "antenas"
}
```

Respuesta (esquema `Respuesta` de `app/api.py`):
```json
{
  "consulta_id": "8c1f2a34-5b6d-4e7f-8a90-1234567890ab",
  "sesion_id": "3f9a1c20-7d4e-4b88-9c12-abcdef012345",
  "historial_guardado": true,
  "estado": "respuesta",
  "respuesta": "La Ordenanza Local sobre instalación de equipos y elementos de telecomunicación (Antenas) de Bilbao regula las condiciones de ubicación, instalación y actualización para procurar el menor impacto visual [F1], prohibiendo con carácter general las instalaciones en fachadas salvo excepciones [F2].",
  "fuentes": [
    {
      "id": "F1",
      "origen": "elasticsearch",
      "titulo_norma": "Ordenanza Local sobre instalación de los equipos y elementos de telecomunicacion (Antenas)",
      "articulo": "Artículo 1",
      "boletin": "BOB núm. 81 (2003-04-30)",
      "vigencia": "vigente",
      "fuente_url": "https://www.bilbao.eus/...",
      "score": 0.0313,
      "fragmento": "Artículo 1. Objeto. La presente Ordenanza tiene por objeto regular las condiciones...",
      "norma_id": "bilbao_antenas",
      "chunk_id": "bilbao_antenas_art_1",
      "municipio": "bilbao",
      "rango": "municipal",
      "fragmento_recortado": false
    }
  ],
  "traza": {
    "pasos": 2,
    "herramientas": ["buscar_normativa"],
    "eventos": [
      {
        "paso": 1,
        "herramienta": "buscar_normativa",
        "argumentos": {
          "pregunta": "¿Qué regula la ordenanza de antenas de Bilbao?",
          "municipio": "bilbao",
          "ambito": "antenas"
        },
        "estado": "ok",
        "tiempo_ms": 420,
        "fuentes": ["F1", "F2", "F3"],
        "escalado": false,
        "intentos": [],
        "error": null
      }
    ]
  }
}
```
