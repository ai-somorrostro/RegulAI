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
