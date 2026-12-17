# Evidencias BDA: Redundancia, API Key en Metricbeat y Alertas en Kibana

## 1. Metricbeat autenticado por API Key

Se sustituyó la autenticación por usuario/contraseña (`elastic`) por `api_key` (`regulai-metricbeat`, ID `usqUK6IBnyJxHG73l9XZ`) en `/etc/metricbeat/metricbeat.yml` de las 5 VMs (`g3-es-node-1`, `g3-es-node-2`, `g3-es-node-3`, `g3-logstash-kibana` y `g3-gpu`), recogiendo métricas de CPU, RAM, disco y sistema mediante `infra/metricbeat/modules.d/system.yml`.

## 2. Alertas configuradas en Kibana (`192.168.136.195:5601`)

Se creó el conector **`RegulAI Server Log`** (`.server-log`, ID `106a8791-512d-4a19-916d-1a7bb2bd952d`) y 3 reglas automáticas con evaluación cada 5 minutos (exportadas en `infra/kibana/regulai_alertas.json`):

1. **`Alerta: Errores en Chatbot RegulAI`** (ID `82e41d9f-0af2-4636-a46a-a7bd474b23f8`): consulta sobre `chat-history-*` cuando `estado: error` en los últimos 15 minutos (`>= 1` coincidencia).
2. **`Alerta: CPU alta en VMs (>85%)`** (ID `aa91df16-3dcb-406a-b1ba-aac08cae6179`): consulta sobre `metricbeat-*` cuando `system.cpu.total.norm.pct >= 0.85` en los últimos 5 minutos (`>= 1` muestra).
3. **`Alerta: Memoria alta en VMs (>85%)`** (ID `f458da10-81f3-4765-ae2f-fdd0ed6a1d56`): consulta sobre `metricbeat-*` cuando `system.memory.actual.used.pct >= 0.85` en los últimos 5 minutos (`>= 1` muestra).

## 3. Prueba en vivo de redundancia y alta disponibilidad

Se detuvo el servicio `elasticsearch` en el nodo maestro activo `g3-es-node-3` (`192.168.136.186`) manteniendo operativos `g3-es-node-1` (`192.168.136.233`) y `g3-es-node-2` (`192.168.136.246`):

| Fase | Estado clúster | Nodos activos | Shards primarios | Docs `regulai-articulos` | Búsqueda `antenas` | Kibana HTTP |
|---|---|---:|---:|---:|---:|---:|
| Antes de la caída | `green` | 3 | 58 / 58 | 6.898 | 87 hits | 200 |
| Durante caída (`g3-es-node-3` parado) | `yellow` | 2 | 58 / 58 (100 %) | 6.898 (100 %) | 87 hits | 200 |
| Tras levantar `g3-es-node-3` | Rebalanceo -> `green` | 3 | 58 / 58 | 6.898 | 87 hits | 200 |

Con 1 de los 3 nodos caído, el clúster mantuvo el 100 % de los shards primarios y documentos disponibles, las búsquedas devolvieron exactamente los mismos 87 resultados y Kibana continuó operativo (`HTTP 200`).
