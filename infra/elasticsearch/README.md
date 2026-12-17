# Plantillas e ILM de Elasticsearch — RegulAI

Las políticas de ciclo de vida (**ILM**) y las plantillas de índice (**Index Templates**) se mantienen en archivos separados para poder aplicarlas directamente contra la API de Elasticsearch:

- **`ilm/`**: políticas de ciclo de vida (`PUT /_ilm/policy/<nombre>`).
- **`templates/`**: plantillas de settings, mappings y enlace a ILM (`PUT /_index_template/<nombre>`).

## Por qué `scraping-log-*` no usa rollover y `chat-history-*` sí

- **`scraping-log-*` (`regulai-scraping-ilm`):** Logstash ya crea un índice nuevo por día (`scraping-log-YYYY.MM.dd`). Añadir `rollover` sin un alias de escritura único provoca que la acción de rollover falle y el índice nunca llegue a la fase `delete`. Por eso usa `hot` vacío y pasa directamente a `delete` a los 90 días.
- **`chat-history-*` (`regulai-chat-history-ilm`):** la API escribe siempre sobre el alias de escritura **`chat-history-write`** (que apunta a `chat-history-000001`, `000002`, etc.). Cuando el índice activo alcanza `30d` o `5gb` en el shard primario, ILM hace *rollover* automático creando el siguiente índice y moviendo el alias, y elimina índices antiguos a los `180d`. Las lecturas y dashboards siguen consultando `chat-history-*`.

## Cómo aplicar políticas y plantillas

```bash
# 1. Políticas ILM
curl -sk -u elastic:"$ES_ELASTIC_PASSWORD" -X PUT "https://192.168.136.246:9200/_ilm/policy/regulai-scraping-ilm" \
  -H "Content-Type: application/json" -d @infra/elasticsearch/ilm/regulai-scraping-ilm.json

curl -sk -u elastic:"$ES_ELASTIC_PASSWORD" -X PUT "https://192.168.136.246:9200/_ilm/policy/regulai-chat-history-ilm" \
  -H "Content-Type: application/json" -d @infra/elasticsearch/ilm/regulai-chat-history-ilm.json

# 2. Plantillas de índice
curl -sk -u elastic:"$ES_ELASTIC_PASSWORD" -X PUT "https://192.168.136.246:9200/_index_template/regulai-articulos-template" \
  -H "Content-Type: application/json" -d @infra/elasticsearch/templates/regulai-articulos-template.json

curl -sk -u elastic:"$ES_ELASTIC_PASSWORD" -X PUT "https://192.168.136.246:9200/_index_template/scraping-log-template" \
  -H "Content-Type: application/json" -d @infra/elasticsearch/templates/scraping-log-template.json

curl -sk -u elastic:"$ES_ELASTIC_PASSWORD" -X PUT "https://192.168.136.246:9200/_index_template/regulai-chat-history-v1" \
  -H "Content-Type: application/json" -d @infra/elasticsearch/chat-history-template.json
```

Para inicializar el alias `chat-history-write` y su índice `chat-history-000001`, ejecuta:

```bash
/opt/regulai/venv/bin/python -m scripts.setup_history
```
