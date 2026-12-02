import json
import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from app import agent, api


DOC = {'titulo_norma': 'Ordenanza de antenas', 'articulo': 'Artículo 3',
       'norma_id': 'norma-1', 'chunk_id': 'chunk-1', 'municipio': 'bilbao',
       'rango': 'municipal', 'fragmento': 'Se requiere licencia municipal.',
       'fuente_url': 'https://example.org/boletin', 'score': 0.02, 'vigencia': 'vigente'}


def tool(name='buscar_normativa', arguments=None, call_id='c1'):
    data = {'id': call_id, 'type': 'function', 'function': {
        'name': name, 'arguments': json.dumps(arguments or {'pregunta': 'antenas', 'municipio': 'bilbao'})}}
    call = SimpleNamespace(id=call_id, function=SimpleNamespace(**data['function']))
    call.model_dump = lambda **kwargs: data
    return call


def completion(text=None, calls=None):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text, tool_calls=calls))])


def result():
    return agent.Resultado(respuesta='Se requiere licencia [F1].',
        fuentes=[agent.Fuente(id='F1', origen='elasticsearch', **DOC)],
        traza=agent.Traza(pasos=2, tiempo_ms=12, herramientas=[], motivo_fin='respuesta'))


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.client = MagicMock()
        p = patch.object(agent, 'get_llm', return_value=self.client)
        p.start(); self.addCleanup(p.stop)
        p = patch.object(agent, 'get_settings', return_value=SimpleNamespace(vllm_model='local'))
        p.start(); self.addCleanup(p.stop)

    def responses(self, *responses):
        self.client.chat.completions.create.side_effect = responses

    @patch.object(agent.tools_es, 'buscar_normativa', return_value={'fuentes': [DOC]})
    def test_literal_sources_and_explicit_filter(self, search):
        self.responses(completion(calls=[tool(arguments={'pregunta': 'antenas', 'municipio': 'muskiz'})]),
                       completion('{"respuesta":"Se requiere licencia [F1].", "citas":["F1"]}'))
        response = agent.run_agent('antenas', municipio='bilbao')
        self.assertEqual(search.call_args.kwargs['municipio'], 'bilbao')
        self.assertEqual(response.fuentes[0].fragmento, DOC['fragmento'])
        self.assertEqual(response.traza.pasos, 2)

    @patch.object(agent.tools_es, 'buscar_normativa', return_value={'fuentes': [DOC]})
    def test_fabricated_citation_never_published(self, search):
        self.responses(completion(calls=[tool()]), *[completion('{"respuesta":"Inventado [F99]", "citas":["F99"]}')]*3)
        response = agent.run_agent('antenas')
        self.assertEqual(response.traza.pasos, 4)
        self.assertEqual(response.traza.motivo_fin, 'respuesta_no_validada')
        self.assertNotIn('Inventado', response.respuesta)
        self.assertEqual(response.fuentes, [])

    @patch.object(agent.tools_es, 'buscar_normativa', return_value={'fuentes': [DOC]})
    def test_tool_loop_stops_at_four_model_calls(self, search):
        self.responses(*[completion(calls=[tool()])]*4)
        response = agent.run_agent('antenas')
        self.assertEqual(self.client.chat.completions.create.call_count, 4)
        self.assertEqual(search.call_count, 3)
        self.assertEqual(response.traza.motivo_fin, 'respuesta_no_validada')
        self.assertEqual(self.client.chat.completions.create.call_args.kwargs['tool_choice'], 'none')

    @patch.object(agent.tools_es, 'buscar_normativa', return_value={'fuentes': []})
    def test_empty_evidence_abstains(self, search):
        self.responses(completion(calls=[tool()]), completion('Una norma inventada'))
        response = agent.run_agent('inexistente')
        self.assertEqual(response.traza.motivo_fin, 'sin_cobertura')
        self.assertNotIn('inventada', response.respuesta)

    def test_unknown_tool_does_not_execute(self):
        self.responses(completion(calls=[tool('__import__')]), completion('respuesta'))
        with self.assertRaises(agent.AgentUnavailable):
            agent.run_agent('consulta')

    @patch.object(agent.tools_es, 'buscar_normativa', side_effect=RuntimeError('password=secret'))
    def test_failure_is_not_absence(self, search):
        self.responses(completion(calls=[tool()]), completion('sin datos'))
        with self.assertRaises(agent.AgentUnavailable) as error:
            agent.run_agent('consulta')
        self.assertNotIn('secret', str(error.exception))

    def test_fragment_preserves_literal_whitespace(self):
        sources, budget = {}, [3000]
        text = '  Artículo literal.\n'
        agent._collect({'fuentes': [dict(DOC, fragmento=text)]}, sources, budget)
        self.assertEqual(sources['F1'].fragmento, text)

    def test_context_is_bounded_even_for_repeated_sources(self):
        sources, budget = {}, [3000]
        for _ in range(50):
            agent._collect({'fuentes': [DOC]}, sources, budget)
        self.assertGreaterEqual(budget[0], 0)
        self.assertLess(budget[0], 1000)
        self.assertEqual(len(sources), 1)

    @patch.object(agent.tools_es, 'comparar_municipios', return_value={
        'municipio_a': {'fuentes': [DOC]}, 'municipio_b': {'fuentes': []}})
    def test_comparison_respects_requested_municipalities(self, compare):
        self.responses(completion(calls=[tool('comparar_municipios', {'tema': 'otro', 'municipio_a': 'x', 'municipio_b': 'y'})]),
                       completion('{"respuesta":"Licencia en Bilbao [F1]", "citas":["F1"]}'))
        agent.run_agent('antenas', comparar=('bilbao', 'muskiz'))
        compare.assert_called_once_with(tema='antenas', municipio_a='bilbao', municipio_b='muskiz')


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        p = patch.object(api, 'get_settings', return_value=SimpleNamespace(vllm_model='local', es_index='test'))
        p.start(); self.addCleanup(p.stop)

    @patch.object(api, 'save_history')
    @patch.object(api, 'run_agent', return_value=result())
    def test_answer_and_history_have_same_ids_and_sources(self, run, save):
        response = self.client.post('/preguntar', json={'pregunta': 'antenas', 'municipio': 'Bilbao'})
        self.assertEqual(response.status_code, 200)
        data = response.json(); document, when = save.call_args.args
        self.assertEqual(data['consulta_id'], document['consulta_id'])
        self.assertEqual(data['sesion_id'], document['sesion_id'])
        self.assertEqual(data['fuentes'], document['fuentes'])
        self.assertEqual(document['consulta']['municipio'], 'bilbao')
        self.assertTrue(data['historial_guardado'])

    @patch.object(api, 'save_history', side_effect=RuntimeError('private host'))
    @patch.object(api, 'run_agent', return_value=result())
    def test_history_failure_returns_503(self, run, save):
        response = self.client.post('/preguntar', json={'pregunta': 'antenas'})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail']['codigo'], 'historial_no_disponible')
        self.assertNotIn('private host', response.text)

    @patch.object(api, 'save_history')
    @patch.object(api, 'run_agent', side_effect=agent.AgentUnavailable('internal'))
    def test_agent_failure_is_logged(self, run, save):
        response = self.client.post('/preguntar', json={'pregunta': 'antenas'})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(save.call_args.args[0]['estado'], 'error')

    @patch.object(api, 'run_agent')
    def test_invalid_requests_never_run_agent(self, run):
        for payload in ({'pregunta': '  '}, {'pregunta': 'x'*2001},
                        {'pregunta': 'x', 'municipio': 'Madrid'}, {'pregunta': 'x', 'extra': 1}):
            self.assertEqual(self.client.post('/preguntar', json=payload).status_code, 422)
        self.assertEqual(self.client.post('/comparar', json={'tema': 'x', 'municipio_a': 'Bilbao', 'municipio_b': 'bilbao'}).status_code, 422)
        run.assert_not_called()

    @patch.object(api, 'save_history')
    @patch.object(api, 'run_agent', return_value=result())
    def test_compare_endpoint(self, run, save):
        response = self.client.post('/comparar', json={'tema': 'antenas', 'municipio_a': 'Bilbao', 'municipio_b': 'Muskiz'})
        self.assertEqual(response.status_code, 200)
        run.assert_called_once_with('antenas', comparar=('bilbao', 'muskiz'))
        self.assertEqual(save.call_args.args[0]['endpoint'], '/comparar')

    def test_history_rolls_over_at_utc_midnight(self):
        date = datetime(2026, 12, 3, 0, 30, tzinfo=timezone(timedelta(hours=2)))
        self.assertEqual(api.history_index(date), 'chat-history-2026.12.02')

    @patch.object(api, 'get_history_es')
    def test_history_contract_validated_before_create(self, client):
        data = result().model_dump(mode='json')
        when = datetime(2026, 12, 2, tzinfo=timezone.utc)
        uuid = 'ae0409f9-d84a-4bdb-b291-d78c29078e8b'
        document = dict(data, schema_version='1.0', consulta_id=uuid, sesion_id=uuid,
                        endpoint='/preguntar', consulta={'pregunta': 'antenas', 'sesion_id': uuid},
                        modelo='local', estado='respuesta', error=None, latencia_ms=12)
        document['@timestamp'] = when.isoformat()
        api.save_history(document, when)
        call = client.return_value.create.call_args.kwargs
        self.assertEqual(call['index'], 'chat-history-2026.12.02')
        self.assertEqual(call['id'], uuid)
        self.assertEqual(call['document']['fuentes'], data['fuentes'])
        self.assertNotIn('timestamp', call['document'])
        self.assertIn('@timestamp', call['document'])

    def test_swagger_and_openapi(self):
        self.assertEqual(self.client.get('/docs').status_code, 200)
        schema = self.client.get('/openapi.json').json()
        self.assertTrue({'/preguntar', '/comparar', '/health'}.issubset(schema['paths']))

    @patch.object(api, 'get_es', side_effect=RuntimeError('ES secret'))
    @patch.object(api, 'get_pg', side_effect=RuntimeError())
    @patch.object(api, 'get_llm', side_effect=RuntimeError())
    @patch.object(api, 'get_history_es', side_effect=RuntimeError())
    def test_health_degraded_without_exposing_exceptions(self, *mocks):
        response = self.client.get('/health')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['status'], 'degraded')
        self.assertNotIn('secret', response.text)


if __name__ == '__main__':
    unittest.main()
