"""API REST, web de chat e historial v1. Ejecutar: python -m uvicorn app.api:app --port 8088."""
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import Field, field_validator

from app.agent import Fuente, Resultado, StrictModel, Traza, run_agent
from app.config import get_es, get_history_es, get_llm, get_pg, get_settings
from app.tools_es import normalizar

_INDEX_HTML = Path(__file__).with_name('index.html')

app = FastAPI(title='RegulAI', version='0.2.0', description='Agente RAG con fuentes del catálogo y traza de herramientas.')
Municipio = Literal['bilbao', 'barakaldo', 'basauri', 'portugalete', 'muskiz', 'general']
Ambito = Literal['construccion', 'eventos_via_publica', 'fiscal', 'antenas', 'estetica', 'general']


class Pregunta(StrictModel):
    pregunta: str = Field(min_length=1, max_length=2000)
    municipio: Municipio | None = None
    ambito: Ambito | None = None
    sesion_id: UUID = Field(default_factory=uuid4)

    @field_validator('municipio', 'ambito', mode='before')
    @classmethod
    def normalize(cls, value):
        return normalizar(value) if isinstance(value, str) else value


class Comparacion(StrictModel):
    tema: str = Field(min_length=1, max_length=2000)
    municipio_a: Municipio
    municipio_b: Municipio
    sesion_id: UUID = Field(default_factory=uuid4)

    @field_validator('municipio_a', 'municipio_b', mode='before')
    @classmethod
    def normalize(cls, value):
        return normalizar(value) if isinstance(value, str) else value

    @field_validator('municipio_b')
    @classmethod
    def distinct(cls, value, info):
        if value == info.data.get('municipio_a'):
            raise ValueError('Selecciona dos municipios distintos')
        return value


class Respuesta(Resultado):
    consulta_id: UUID
    sesion_id: UUID
    historial_guardado: bool


class Historial(StrictModel):
    schema_version: Literal['1.0']
    timestamp: datetime = Field(alias='@timestamp')
    consulta_id: UUID
    sesion_id: UUID
    endpoint: Literal['/preguntar', '/comparar']
    consulta: Pregunta | Comparacion
    modelo: str
    estado: Literal['respuesta', 'sin_cobertura', 'respuesta_no_validada', 'error']
    error: str | None
    latencia_ms: int = Field(ge=0)
    respuesta: str | None
    fuentes: list[Fuente]
    traza: Traza | None


def history_index(when):
    return 'chat-history-' + when.astimezone(timezone.utc).strftime('%Y.%m.%d')


def save_history(document, when):
    # create + ID único: nunca sobrescribir una consulta anterior.
    document = Historial.model_validate(document).model_dump(mode='json', by_alias=True)
    get_history_es().create(index=history_index(when), id=document['consulta_id'], document=document)


def execute(request, endpoint):
    started = perf_counter()
    when, query_id = datetime.now(timezone.utc), uuid4()
    payload = request.model_dump(mode='json')
    result, error = None, None
    try:
        if endpoint == '/comparar':
            result = run_agent(request.tema, comparar=(request.municipio_a, request.municipio_b))
        else:
            result = run_agent(request.pregunta, request.municipio, request.ambito)
    except Exception:
        # No devolver excepciones de clientes: pueden contener URLs o datos internos.
        error = 'agente_no_disponible'
    document = {
        'schema_version': '1.0', '@timestamp': when.isoformat(),
        'consulta_id': str(query_id), 'sesion_id': str(request.sesion_id),
        'endpoint': endpoint, 'consulta': payload,
        'modelo': get_settings().vllm_model,
        'estado': 'error' if error else result.traza.motivo_fin,
        'error': error, 'latencia_ms': round((perf_counter() - started) * 1000),
        'respuesta': result.respuesta if result else None,
        'fuentes': [f.model_dump(mode='json') for f in result.fuentes] if result else [],
        'traza': result.traza.model_dump(mode='json') if result else None,
    }
    try:
        save_history(document, when)
    except Exception:
        raise HTTPException(503, detail={'codigo': 'historial_no_disponible',
                                       'consulta_id': str(query_id)}) from None
    if error:
        raise HTTPException(503, detail={'codigo': error, 'consulta_id': str(query_id)})
    return Respuesta(**result.model_dump(), consulta_id=query_id, sesion_id=request.sesion_id,
                     historial_guardado=True)


@app.get('/', response_class=HTMLResponse, include_in_schema=False)
def ui_index():
    return HTMLResponse(_INDEX_HTML.read_text(encoding='utf-8'))


@app.post('/preguntar', response_model=Respuesta, responses={503: {'description': 'Agente o historial no disponible'}})
def preguntar(request: Pregunta):
    return execute(request, '/preguntar')


@app.post('/comparar', response_model=Respuesta, responses={503: {'description': 'Agente o historial no disponible'}})
def comparar(request: Comparacion):
    return execute(request, '/comparar')


@app.get('/health')
def health():
    checks = {}
    def check(name, operation):
        try:
            checks[name] = bool(operation())
        except Exception:
            checks[name] = False
    check('elasticsearch', lambda: get_es().count(index=get_settings().es_index)['count'] > 0)
    def postgres():
        with get_pg() as conn:
            return conn.execute('SELECT 1 AS ok').fetchone()['ok'] == 1
    check('postgresql', postgres)
    check('vllm', lambda: get_settings().vllm_model in [m.id for m in get_llm().models.list().data])
    check('historial', lambda: get_history_es().security.has_privileges(body={
        'index': [{'names': ['chat-history-*'], 'privileges': ['create_doc', 'auto_configure']}]
    })['has_all_requested'])
    ok = all(checks.values())
    return JSONResponse(status_code=200 if ok else 503, content={'status': 'ok' if ok else 'degraded', 'servicios': checks})
