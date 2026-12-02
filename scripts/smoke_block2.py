"""Prueba integrada de API e historial; las consultas de prueba quedan registradas."""
import json
import os
from datetime import datetime, timezone
from uuid import uuid4

import httpx
from dotenv import dotenv_values
from elasticsearch import Elasticsearch

from app.config import ROOT, get_settings


def main():
    s = get_settings()
    env = {**dotenv_values(ROOT / '.env.cluster'), **os.environ}
    session = str(uuid4())
    with httpx.Client(base_url='http://127.0.0.1:8088', timeout=600) as http, Elasticsearch(
        [h.strip() for h in s.es_hosts.split(',')], ca_certs=s.es_ca,
        basic_auth=(env.get('ES_ELASTIC_USER', 'elastic'), env['ES_ELASTIC_PASSWORD']),
        request_timeout=30,
    ) as reader:
        health = http.get('/health')
        assert health.status_code == 200, health.text
        assert http.get('/docs').status_code == 200
        assert '/comparar' in http.get('/openapi.json').json()['paths']
        print('health/docs/OpenAPI: OK', flush=True)
        cases = [
            ('/preguntar', {'pregunta': '¿Qué regula la ordenanza de antenas de Bilbao?', 'municipio': 'bilbao', 'ambito': 'antenas'}),
            ('/comparar', {'tema': 'antenas de telefonía', 'municipio_a': 'bilbao', 'municipio_b': 'muskiz'}),
            ('/preguntar', {'pregunta': '¿Cuántas normas hay en Bilbao? Usa las estadísticas del catálogo.', 'municipio': 'bilbao'}),
        ]
        for endpoint, body in cases:
            index = 'chat-history-' + datetime.now(timezone.utc).strftime('%Y.%m.%d')
            response = http.post(endpoint, json=dict(body, sesion_id=session))
            assert response.status_code == 200, response.text
            data = response.json()
            assert data['historial_guardado'] and data['sesion_id'] == session
            assert 1 <= data['traza']['pasos'] <= 4
            assert data['traza']['motivo_fin'] == 'respuesta', data
            assert data['fuentes'], data
            # GET por ID es realtime; no depende del refresh del índice.
            stored = reader.get(index=index, id=data['consulta_id'])['_source']
            assert stored['respuesta'] == data['respuesta']
            assert stored['fuentes'] == data['fuentes']
            assert stored['traza'] == data['traza']
            assert stored['sesion_id'] == session and stored['schema_version'] == '1.0'
            print(json.dumps({'endpoint': endpoint, 'consulta_id': data['consulta_id'],
                              'respuesta': data['respuesta'], 'pasos': data['traza']['pasos'],
                              'herramientas': [x['herramienta'] for x in data['traza']['herramientas']],
                              'fuentes': len(data['fuentes']), 'historial': 'verificado'}, ensure_ascii=False), flush=True)
        assert http.post('/preguntar', json={'pregunta': ' '}).status_code == 422
        print('Validación 422: OK', flush=True)


if __name__ == '__main__':
    main()
