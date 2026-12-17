"""API REST, web de chat e historial v1. Ejecutar: python -m uvicorn app.api:app --port 8088."""
import logging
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
logger = logging.getLogger(__name__)

app = FastAPI(title='RegulAI', version='0.2.0', description='Agente RAG con fuentes del catálogo y traza de herramientas.')
Municipio = Literal['bilbao', 'barakaldo', 'basauri', 'portugalete', 'muskiz', 'general']
Ambito = Literal['construccion', 'eventos_via_publica', 'fiscal', 'antenas', 'estetica', 'general']


class TurnoConversacion(StrictModel):
    role: Literal['user', 'assistant']
    content: str = Field(min_length=1, max_length=2000)


class Pregunta(StrictModel):
    pregunta: str = Field(min_length=1, max_length=2000)
    municipio: Municipio | None = None
    ambito: Ambito | None = None
    sesion_id: UUID = Field(default_factory=uuid4)
    historial: list[TurnoConversacion] = Field(default_factory=list, max_length=8, exclude=True)

    @field_validator('municipio', 'ambito', mode='before')
    @classmethod
    def normalize(cls, value):
        return normalizar(value) if isinstance(value, str) else value


class Respuesta(Resultado):
    consulta_id: UUID
    sesion_id: UUID
    historial_guardado: bool


class Historial(StrictModel):
    schema_version: Literal['1.0']
    timestamp: datetime = Field(alias='@timestamp')
    consulta_id: UUID
    sesion_id: UUID
    endpoint: Literal['/preguntar']
    consulta: Pregunta
    modelo: str
    estado: Literal['respuesta', 'sin_cobertura', 'respuesta_no_validada', 'error']
    error: str | None
    latencia_ms: int = Field(ge=0)
    respuesta: str | None
    fuentes: list[Fuente]
    traza: Traza | None


def history_index(when=None):
    # Alias gestionado por ILM (rollover automático desde chat-history-000001).
    return 'chat-history-write'


def save_history(document, when):
    # create + ID único: nunca sobrescribir una consulta anterior.
    document = Historial.model_validate(document).model_dump(mode='json', by_alias=True)
    get_history_es().create(index=history_index(when), id=document['consulta_id'], document=document)


def execute(request):
    started = perf_counter()
    when, query_id = datetime.now(timezone.utc), uuid4()
    payload = request.model_dump(mode='json')
    result, error = None, None
    try:
        result = run_agent(request.pregunta, request.municipio, request.ambito,
                           [turn.model_dump() for turn in request.historial])
    except Exception:
        # No devolver excepciones de clientes: pueden contener URLs o datos internos.
        error = 'agente_no_disponible'
    document = {
        'schema_version': '1.0', '@timestamp': when.isoformat(),
        'consulta_id': str(query_id), 'sesion_id': str(request.sesion_id),
        'endpoint': '/preguntar', 'consulta': payload,
        'modelo': get_settings().vllm_model,
        'estado': 'error' if error else result.traza.motivo_fin,
        'error': error, 'latencia_ms': round((perf_counter() - started) * 1000),
        'respuesta': result.respuesta if result else None,
        'fuentes': [f.model_dump(mode='json') for f in result.fuentes] if result else [],
        'traza': result.traza.model_dump(mode='json') if result else None,
    }
    history_saved = True
    try:
        save_history(document, when)
    except Exception:
        history_saved = False
        logger.exception('No se pudo guardar el historial de la consulta %s', query_id)
    if error:
        raise HTTPException(503, detail={'codigo': error, 'consulta_id': str(query_id),
                                         'historial_guardado': history_saved})
    return Respuesta(**result.model_dump(), consulta_id=query_id, sesion_id=request.sesion_id,
                     historial_guardado=history_saved)


@app.get('/', response_class=HTMLResponse, include_in_schema=False)
def ui_index():
    return HTMLResponse(_INDEX_HTML.read_text(encoding='utf-8'))


@app.post('/preguntar', response_model=Respuesta, responses={503: {'description': 'Agente no disponible'}})
def preguntar(request: Pregunta):
    return execute(request)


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
