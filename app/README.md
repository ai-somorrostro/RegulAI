# Bloque 1: configuración, vLLM y herramientas

Desde la raíz del repositorio, usar el entorno de g3-gpu (`/opt/regulai/venv`).
Las dependencias de la aplicación están en [requirements.txt](../requirements.txt).
El entorno comprobado usa vLLM 0.34.0; se mantiene separado de las dependencias
para no reinstalar PyTorch/CUDA al instalar la aplicación.

1. Completar `.env.cluster` a partir de [.env.cluster.example](../.env.cluster.example).
   Se carga desde la raíz del repositorio; las variables del proceso tienen prioridad.
   No usar el usuario `elastic`: las búsquedas usan `ES_API_KEY_APP` y TLS con `ES_CA`.
2. Iniciar la tarea **RegulAI: vLLM (bloque 1)** o ejecutar:

   ```bash
   /opt/regulai/venv/bin/python -m scripts.serve_vllm
   ```

   El servidor escucha en `127.0.0.1:8000`, con Qwen3.5-35B-A3B-GPTQ-Int4,
   contexto de 8192 tokens y límite de memoria GPU 0.88. El parser `qwen3_coder`
   sigue la [receta oficial de vLLM](https://github.com/vllm-project/recipes/blob/main/Qwen/Qwen3.5.md).
   El modelo e5 se ejecuta en CPU por defecto para reservar la GPU para vLLM.
3. Comprobar el bloque:

   ```bash
   /opt/regulai/venv/bin/python -m unittest discover -s tests -v
   /opt/regulai/venv/bin/python -m scripts.smoke_block1
   ```

   La prueba real comprueba `/v1/models`, una llamada automática a herramientas,
   las cuatro herramientas, el escalado de Muskiz para antenas y la concordancia
   del número de normas de Bilbao entre ES y PostgreSQL. Requiere modelos
   descargados, acceso al clúster, PostgreSQL y el servidor de inferencia activo.

## Contratos de las herramientas

- `buscar_normativa(pregunta, municipio=None, ambito=None)`: devuelve `fuentes`,
  `intentos`, `escalado` y el criterio de cobertura. `fragmento` conserva el texto
  literal; `score` es la suma RRF (constante 60), no una probabilidad.
- `comparar_municipios(tema, municipio_a, municipio_b)`: devuelve dos búsquedas,
  bajo `municipio_a` y `municipio_b`; ejecuta ambas en paralelo.
- `estadisticas_normativa(municipio=None)`: devuelve normas distintas, fragmentos
  y grupos por municipio, ámbito y vigencia. Pagina con agregaciones composite.
- `consultar_catalogo_sql(municipio)`: devuelve metadatos del catálogo PostgreSQL
  usando parámetros SQL y una transacción de solo lectura.

`ambito` es el **tema** (`construccion`, `eventos_via_publica`, `fiscal`, `antenas`,
`estetica`, `general`). `rango` es la **jerarquía** (`municipal`, `foral`,
`autonomico`, `estatal`). Los documentos supramunicipales tienen municipio `general`.
La aplicación detecta si los filtros y agregaciones requieren el campo directo
`keyword` (mapping de la ingesta) o su subcampo `.keyword` (mapping del clúster actual).
En g3-gpu se ha verificado PostgreSQL por `PG_HOST=127.0.0.1`; la conexión por la
IP de red configurada originalmente se cerraba antes de autenticar.

La cobertura es una heurística: para ruido y antenas exige además coincidencias
del tema en el título de la norma, para que una mención incidental en un PGOU o
una tasa no se confunda con una ordenanza propia. Para todos los temas exige
coincidencias BM25 antes de aceptar los
vecinos kNN de un nivel. Si no las hay, prueba el siguiente nivel. Esto evita que
kNN, que siempre devuelve vecinos, impida cualquier escalado; no demuestra la
inexistencia de una ordenanza y puede fallar con sinónimos o menciones incidentales.
Se devuelve la traza de niveles para que el agente pueda explicar esa limitación.
Los errores de servicios se propagan: no se confunden con ausencia de normativa.

La vigencia y los enlaces son los del catálogo ingerido; no se certifica su
actualidad en el boletín oficial. El historial y sus permisos se implementarán
en el bloque 2: la clave de lectura actual no basta para escribir `chat-history-*`.

## Verificación realizada (2026-12-02, g3-gpu)

- Ocho pruebas unitarias correctas y prueba integrada completa con salida 0.
- `/v1/models` y llamada automática a `estadisticas_normativa`: correctos.
- Antenas en Bilbao: seis fuentes municipales; Muskiz: seis fuentes estatales
  tras recorrer municipal → foral → autonómico → estatal.
- Ruido en Basauri: fuentes recuperadas con escalado.
- Bilbao: siete normas tanto en ES como en PostgreSQL; 1.245 fragmentos en ES.

El proceso de vLLM se inicia en primer plano mediante la tarea o el comando
indicado; no se ha instalado un servicio de arranque automático del sistema.

# Bloque 2: agente, API e historial

El [agente](agent.py) usa las cuatro herramientas del bloque 1 y hace como máximo
cuatro llamadas a vLLM (hasta dos herramientas por llamada, ninguna en el último
paso). Los argumentos se validan con Pydantic y solo se ejecutan herramientas de
una lista cerrada. Los filtros explícitos del usuario prevalecen sobre los del modelo.

El contexto contiene una selección limitada de fragmentos literales; los recortes
se indican con `fragmento_recortado`. Las fuentes del catálogo y las agregaciones
llevan un `origen` distinto de los artículos. La respuesta cita sus IDs `[F1]`, etc.
Se comprueba que esos IDs existen y coinciden con la lista de citas; esto comprueba
la procedencia, **no la corrección semántica de cada afirmación del modelo**.
La evaluación de calidad corresponde al bloque 3. La traza enumera herramientas,
argumentos, fuentes, escalado, errores y tiempos; no expone razonamiento interno.

## Preparación y arranque

Una sola vez, preparar la plantilla de índices y la clave de escritura:

```bash
/opt/regulai/venv/bin/python -m scripts.setup_history
```

Este comando usa explícitamente las credenciales administrativas locales. La API
solo utiliza `ES_API_KEY_APP` para normativa y `ES_API_KEY_HISTORY` para historial.
La nueva clave permite `create_doc` y `auto_configure` en `chat-history-*`, sin
lectura, borrado ni sobrescritura, y caduca a los 90 días. El comando conserva una
clave existente: para renovarla, retirar su entrada local y ejecutar de nuevo;
revocar la clave anterior desde la administración de Elasticsearch.
La [plantilla](../infra/elasticsearch/chat-history-template.json) se aplica a índices
nuevos. El modelo [Historial](api.py) es el contrato JSON v1 provisional definido
en este bloque; no se encontró un contrato BDA anterior en el repositorio.

Con vLLM activo, usar la tarea **RegulAI: API (bloque 2)** o:

```bash
/opt/regulai/venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port 8089
```

También se pueden ejecutar como servicios temporales del usuario, independientes
de la terminal (no se instalan servicios permanentes ni arranque al reiniciar):

```bash
systemd-run --user --unit=regulai-vllm --collect \
  --property=WorkingDirectory="$PWD" \
  /opt/regulai/venv/bin/python -m scripts.serve_vllm
systemd-run --user --unit=regulai-api --collect \
  --property=WorkingDirectory="$PWD" \
  /opt/regulai/venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port 8089
journalctl --user -u regulai-api -u regulai-vllm -n 40 --no-pager
# Para detenerlos:
systemctl --user stop regulai-api regulai-vllm
```

La aplicación sirve la web y la API en el puerto remoto `8089`. En Antigravity,
reenviar el puerto remoto `8089` al puerto local `8088`; así se abre la web en
`http://127.0.0.1:8088/` y Swagger en `http://127.0.0.1:8088/docs`.

```bash
curl http://127.0.0.1:8088/health
curl -X POST http://127.0.0.1:8088/preguntar \
  -H 'Content-Type: application/json' \
  -d '{"pregunta":"¿Qué regula la ordenanza de antenas de Bilbao?","municipio":"bilbao","ambito":"antenas"}'
curl -X POST http://127.0.0.1:8088/comparar \
  -H 'Content-Type: application/json' \
  -d '{"tema":"antenas de telefonía","municipio_a":"bilbao","municipio_b":"muskiz"}'
```

Los municipios admitidos son Bilbao, Barakaldo, Basauri, Portugalete, Muskiz y
`general` (catálogo supramunicipal). Se normalizan mayúsculas y tildes. Las preguntas
admiten hasta 2.000 caracteres. `sesion_id` es un UUID opcional; se devuelve uno
nuevo si falta. Agrupa el historial, pero todavía no incorpora memoria conversacional.

## Contrato de respuesta e historial

La respuesta incluye `consulta_id`, `sesion_id`, `respuesta`, `fuentes`, `traza` y
`historial_guardado`. Las fuentes contienen título, artículo, boletín, vigencia,
URL, score RRF (nulo para SQL/estadísticas), fragmento y procedencia.

Cada petición válida a `/preguntar` o `/comparar` intenta crear un documento en
`chat-history-YYYY.MM.dd`, con la fecha UTC de inicio de la consulta y su UUID como ID:

| Campo | Contenido |
|---|---|
| `schema_version` | `1.0` |
| `@timestamp` | Fecha UTC de inicio |
| `consulta_id`, `sesion_id` | UUID de consulta y sesión |
| `endpoint`, `consulta` | Endpoint y petición validada |
| `modelo` | Modelo configurado en vLLM |
| `estado` | `respuesta`, `sin_cobertura`, `respuesta_no_validada` o `error` |
| `respuesta`, `fuentes`, `traza` | Mismo resultado que devuelve la API |
| `latencia_ms` | Tiempo hasta iniciar la escritura del historial |
| `error` | Código de error sanitizado o nulo |

Si falla el agente, se registra el error y se devuelve HTTP 503. Si falla el
historial, se devuelve 503 `historial_no_disponible`: no se afirma que la consulta
haya quedado guardada. No hay cola de reintentos para escrituras fallidas en este
bloque. Peticiones inválidas devuelven 422 y no se registran como consultas.
`/health` comprueba ES, PostgreSQL, vLLM y permisos del historial (no la carga de e5);
no genera documentos y devuelve 503 si algún servicio falla.

Para Kibana, crear una vista de datos `chat-history-*` usando `@timestamp`. Permite
analizar latencia, estado, número de pasos y herramientas utilizadas. Las sesiones
y respuestas se guardan completas; no hay una política de retención automática.

## Comprobación del bloque 2

```bash
/opt/regulai/venv/bin/python -m unittest discover -s tests -v
/opt/regulai/venv/bin/python -m scripts.smoke_block2
```

La prueba integrada comprueba `/health`, Swagger/OpenAPI, preguntas, comparaciones,
estadísticas y validación 422; lee de Elasticsearch cada documento por su UUID y
lo compara con la respuesta HTTP. Solo este script usa credenciales administrativas
para la lectura de comprobación; la API utiliza exclusivamente sus claves limitadas.
Las consultas de prueba permanecen en el historial, agrupadas bajo un UUID de sesión.

Verificado en g3-gpu el 2026-12-02: 26 pruebas unitarias correctas y prueba integrada
completa con salida 0. Pregunta normativa, comparación Bilbao/Muskiz y estadísticas
de Bilbao resueltas en dos pasos cada una; los tres documentos de historial se
leyeron por ID y coincidieron con respuesta, fuentes, traza y sesión de la API.
