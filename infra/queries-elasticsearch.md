# Consultas complejas a Elasticsearch — RegulAI

Colección de consultas representativas sobre los índices `regulai-articulos-v2`, `chat-history-*` y `scraping-log-*` del clúster de 3 nodos (`192.168.136.233`, `192.168.136.246`, `192.168.136.186`).

---

## 1. Búsqueda jurídica tolerante a erratas (`bool` + `fuzziness` + `highlight`)

**Pregunta:** *¿Qué artículos vigentes de Bilbao sobre antenas mencionan fachadas o impacto visual, tolerando erratas tipográficas y resaltando los fragmentos coincidentes?*

```json
GET regulai-articulos-v2/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "texto": {
              "query": "antenas fachadas",
              "fuzziness": "AUTO"
            }
          }
        }
      ],
      "filter": [
        { "term": { "municipio": "bilbao" } },
        { "term": { "ambito": "antenas" } }
      ],
      "should": [
        {
          "match_phrase": {
            "texto": {
              "query": "impacto visual",
              "slop": 2
            }
          }
        }
      ],
      "must_not": [
        { "term": { "vigencia": "derogada" } }
      ]
    }
  },
  "highlight": {
    "fields": {
      "texto": {}
    }
  }
}
```

**Interpretación:**
- `filter` restringe de forma exacta y cacheable por `municipio` y `ambito` sin afectar al `_score`.
- `must` aplica `fuzziness: "AUTO"` para tolerar faltas ortográficas (p. ej. *antena/antenas* o erratas leves).
- `should` con `match_phrase` y `slop: 2` prioriza en el ranking los artículos donde aparece la expresión *«impacto visual»* con hasta 2 palabras intermedias.
- `must_not` excluye normativa con `vigencia: "derogada"`.
- `highlight` devuelve en `hits.hits[].highlight.texto` los fragmentos exactos resaltados con `<em>...</em>`.

---

## 2. Inventario normativo jerárquico (agregación + sub-agregaciones)

**Pregunta:** *¿Cuántos artículos indexados hay por municipio y, dentro de cada municipio, cómo se reparten por ámbito y vigencia?*

```json
GET regulai-articulos-v2/_search
{
  "size": 0,
  "aggs": {
    "por_municipio": {
      "terms": { "field": "municipio", "size": 10 },
      "aggs": {
        "por_ambito": {
          "terms": { "field": "ambito", "size": 10 },
          "aggs": {
            "por_vigencia": {
              "terms": { "field": "vigencia", "size": 5 }
            }
          }
        }
      }
    }
  }
}
```

**Interpretación:**
- `size: 0` evita devolver documentos y devuelve únicamente los cubos agregados, reduciendo latencia y tráfico.
- Permite detectar rápidamente desequilibrios de cobertura entre municipios (p. ej. volumen de Bilbao o Barakaldo frente a Muskiz) y comprobar que no haya fragmentos derogados sin filtrar.

---

## 3. Monitorización del chatbot (`date_histogram` + métricas sobre `chat-history-*`)

**Pregunta:** *¿Cuántas consultas recibe `/preguntar` cada día, cuál es su latencia media y cómo se distribuyen por estado (`respuesta`, `sin_cobertura`, `respuesta_no_validada`, `error`)?*

```json
GET chat-history-*/_search
{
  "size": 0,
  "aggs": {
    "por_dia": {
      "date_histogram": {
        "field": "@timestamp",
        "calendar_interval": "day"
      },
      "aggs": {
        "latencia_media_ms": {
          "avg": { "field": "latencia_ms" }
        },
        "por_estado": {
          "terms": { "field": "estado", "size": 5 }
        }
      }
    }
  }
}
```

**Interpretación:**
- Alimenta los paneles de Kibana sobre uso real y SLA de respuesta del agente (`latencia_ms`).
- Un repunte en `sin_cobertura` o `respuesta_no_validada` indica falta de normativa indexada o problemas en la validación de citas `[F#]`.

---

## 4. Auditoría de adquisición e idempotencia (`scraping-log-*`)

**Pregunta:** *En las últimas 24 horas, ¿cuántos eventos de cada tipo (`doc_new`, `not_modified`, `fetch_error`) ha generado cada fuente y cuál ha sido la duración media de descarga?*

```json
GET scraping-log-*/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        { "range": { "@timestamp": { "gte": "now-24h" } } }
      ]
    }
  },
  "aggs": {
    "por_fuente": {
      "terms": { "field": "source", "size": 20 },
      "aggs": {
        "por_evento": {
          "terms": { "field": "scraper_event", "size": 10 }
        },
        "duracion_media_ms": {
          "avg": { "field": "duration_ms" }
        }
      }
    }
  }
}
```

**Interpretación:**
- Permite verificar en Kibana que al relanzar el scraper predominan los eventos `not_modified` (304 o `sha256` idéntico) y detectar al instante fuentes con `fetch_error` o tiempos anómalos.
