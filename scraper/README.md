# Módulo de adquisición (`scraper/`) — RegulAI

Vigilancia cortés, idempotente y automatizada de normativa urbanística/actividades, boletines oficiales y geodatos abiertos para los 5 municipios objetivo (**Bilbao**, **Barakaldo**, **Portugalete**, **Basauri** y **Muskiz**).

---

## Instalación

```bash
python3 -m venv .venv
.venv/bin/pip install -r scraper/requirements-scraper.txt
```

## Variables de entorno (`.env.example`)

```dotenv
# Broker y topic de Kafka para publicar novedades
KAFKA_BOOTSTRAP=localhost:9092
KAFKA_TOPIC=regulai.novedades

# Carpeta donde se escribe scraping.log (por defecto: ./logs)
SCRAPER_LOG_DIR=logs

# Email de contacto incluido en el User-Agent cortés
SCRAPER_CONTACT_EMAIL=contacto@regulai.local
```

---

## Fichero → para qué sirve

| Fichero | Para qué sirve |
|---|---|
| `scraper/fuentes.yaml` | Catálogo único de fuentes (activas y desactivadas con motivo), reglas de cortesía (`3s` por dominio, `robots.txt`, reintentos, límite de peticiones) y palabras clave globales. |
| `scraper/scraper.py` | Motor de adquisición cortés: verifica `robots.txt`, `ETag`/`304`, `sha256` en `scraper/state.db`, extrae normativa municipal, BOPV (solo metadatos), COTPV y geodatos, y escribe logs estructurados en `logs/scraping.log`. |
| `scraper/kafka_producer.py` | Publica eventos en Kafka (`KAFKA_TOPIC`) y usa la tabla SQLite `outbox` en `scraper/state.db` cuando Kafka no está disponible, reenviando pendientes al recuperarse la conexión. |
| `scraper/kafka_consumer.py` | Consume eventos de Kafka (`KAFKA_TOPIC`), los limpia con Polars y los guarda de forma idempotente en PostgreSQL (`novedades_scraping`). |
| `scraper/flow.py` | Pipeline Prefect (`@flow` y `@task` con reintentos) y CLI (`--fuente`, `--todas`, `--dry-run`). |
| `scraper/requirements-scraper.txt` | Dependencias aisladas del módulo de adquisición. |
| `infra/logstash/conf.d/scraping.conf` | Propuesta de pipeline Logstash (Grok + `kv`) para indexar `logs/scraping.log` en Elasticsearch (`logs-regulai-scraping`). |

*(Los ficheros generados en ejecución `scraper/state.db`, `data/raw/*/<fecha>/`, `data/geo/` y `logs/` están excluidos en `.gitignore`.)*

---

## Fuentes activas y desactivadas (con motivo)

### Activas (`activa: true`)
- **Webs municipales**: `basauri_normativa`, `muskiz_normativa`, `portugalete_normativa`.
- **Boletines e informes**:
  - `bopv_sumario` (`Ultimo.xml` del BOPV): excluye edictos personales, multas, notificaciones y nombramientos; guarda únicamente metadatos y resumen normativo en JSON.
  - `cotpv_informes` (`copu_bizkaia_2025` y `copu_bizkaia_2026`): informes de la COTPV sobre planeamiento en Bizkaia (incluye **Bilbao** y **Barakaldo**).
- **Geodatos abiertos (`EPSG:25830`)**:
  - `udalplan`: `UDALPLAN_2024_10000_ETRS89.zip` (GeoEuskadi).
  - `planeamiento_bizkaia`: API CKAN de OpenDataBizkaia para los 5 municipios (cubre **Bilbao** y **Barakaldo**).
  - `parcelario_bizkaia`: parcelario catastral abierto de los 5 municipios en OpenDataBizkaia.
  - `servicios_ogc_bizkaia`: `GetCapabilities` WMS/WFS del Catastro de Bizkaia.
  - `afecciones_euskadi`: suelos contaminados (`INV_EMPLAZ_CONTAMINANTES.zip`) y `WMS_KULTURA` (`GetCapabilities`).

### Desactivadas (`activa: false`) y motivo
- `barakaldo_normativa`: bloqueada por `robots.txt` (`User-agent: * Disallow: /`). Cubierta vía `cotpv_informes`, `bopv_sumario`, `planeamiento_bizkaia`, `parcelario_bizkaia` y `udalplan`.
- `bilbao_normativa`: bloqueada por `robots.txt` (`Disallow: /` en `bilbao.eus`) y error SSL en `surbisa.eus`. Cubierta vía `cotpv_informes`, `bopv_sumario`, `planeamiento_bizkaia`, `parcelario_bizkaia` y `udalplan`.
- `bob_sumario`: bloqueada por reto JavaScript anti-bot WAF (`/TSPD/`) en `bizkaia.eus`.
- `visor_geoeuskadi`, `visor_catastro_bizkaia`: visores web JS interactivos (los datos se obtienen por descarga directa/OGC).
- `catastro_estatal`: no cubre País Vasco/Navarra (catastro foral).
- `boe_y_codigotecnico`: textos estables ya consolidados en el corpus.
- `google_y_similares`: prohibido por condiciones de uso y confidencialidad.

---

## Geodatos: campos y sistema de coordenadas

- **Sistema de coordenadas**: `ETRS89 / UTM zona 30N` (`EPSG:25830`).
- **`planeamiento_bizkaia` (CSV OpenDataBizkaia)**: clasificación y calificación pormenorizada del suelo, datos globales de planeamiento por municipio (código INE `0013` Barakaldo, `0015` Basauri, `0020` Bilbao, `0071` Muskiz, `0078` Portugalete) y núcleos rurales.
- **`parcelario_bizkaia` (CSV OpenDataBizkaia)**: referencia/parcela, uso y superficie con clave de agrupación anonimizada (`Codigo_C_1`), **sin datos personales** de propietarios ni NIF.
- **`udalplan` (`UDALPLAN_2024_10000_ETRS89.zip`)**: clasificación y calificación urbanística homogénea a escala 1:10.000 para todo Euskadi.

---

## Ejecución

```bash
# Simulación sin descargas ni escritura en state.db / Kafka
.venv/bin/python scraper/flow.py --todas --dry-run

# Ejecutar una fuente concreta con Prefect + publicación Kafka/outbox
.venv/bin/python scraper/flow.py --fuente bopv_sumario

# Ejecutar todas las fuentes activas
.venv/bin/python scraper/flow.py --todas

# Ejecución directa del motor sin Prefect (solo adquisición)
.venv/bin/python scraper/scraper.py --fuente muskiz_normativa

# Arrancar el consumidor Kafka -> Polars -> PostgreSQL
.venv/bin/python scraper/kafka_consumer.py
```

---

## Acceso a PostgreSQL (`psql`)

La base de datos `regulai` corre en `g3-gpu` (`192.168.136.227:5432`, usuario `regulai`; la contraseña está en `.env.cluster` como `PG_PASSWORD`).

```bash
# Conexión desde g3-gpu o desde un equipo con acceso a la red del clúster
psql -h 192.168.136.227 -p 5432 -U regulai -d regulai
```

Consultas rápidas de comprobación dentro de `psql`:

```sql
-- Listar tablas disponibles
\dt

-- Verificar novedades registradas por el consumidor Kafka (idempotencia por event_id)
SELECT COUNT(*), MAX(procesado_en) FROM novedades_scraping;
SELECT source_id, municipio, COUNT(*) FROM novedades_scraping GROUP BY 1, 2 ORDER BY 3 DESC;

-- Consultar inventario de normas y artículos limpios
SELECT COUNT(*) FROM normas;
SELECT COUNT(*) FROM articulos;
```

---

## Ejecución de `notebooks/limpieza_datos.ipynb`

El notebook `notebooks/limpieza_datos.ipynb` procesa los PDFs de `data/raw/` según `catalogo.csv` (limpieza de cabeceras y euskera, troceado por artículos con solape con Polars y PyMuPDF) y genera los `.jsonl` por municipio más `data/clean/_all_normas.jsonl`.

- **En `g3-gpu` (entorno `/opt/regulai/venv`) o en local (`.venv`):**
  1. Abrir `notebooks/limpieza_datos.ipynb` en Jupyter / VS Code seleccionando el kernel de `.venv` o `/opt/regulai/venv` y ejecutar todas las celdas en orden (**Run All**).
  2. O ejecutarlo en modo desatendido desde la raíz del repositorio:
     ```bash
     /opt/regulai/venv/bin/jupyter nbconvert --to notebook --execute --inplace notebooks/limpieza_datos.ipynb
     ```
