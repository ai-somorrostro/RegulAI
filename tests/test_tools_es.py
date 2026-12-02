import unittest
from types import SimpleNamespace
from unittest.mock import patch, MagicMock
from app import tools_es as t


class ToolTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(t, 'keyword_field', side_effect=lambda field: field)
        patcher.start()
        self.addCleanup(patcher.stop)

    @patch.object(t, 'get_settings', return_value=SimpleNamespace(es_index='test'))
    @patch.object(t, 'get_es')
    def test_mapping_keyword_and_dynamic_text(self, get_es, settings):
        fields = ('municipio', 'ambito', 'rango', 'vigencia', 'norma_id')
        for spec, suffix in [({'type': 'keyword'}, ''),
                             ({'type': 'text', 'fields': {'keyword': {'type': 'keyword'}}}, '.keyword')]:
            t.keyword_fields.cache_clear()
            get_es.return_value.indices.get_mapping.return_value = {
                'test': {'mappings': {'properties': {f: spec for f in fields}}}}
            self.assertEqual(t.keyword_fields(), {f: f + suffix for f in fields})
        t.keyword_fields.cache_clear()

    def test_rrf_deduplicates_and_preserves_literal(self):
        a = {'_id': 'a', '_source': {'texto': 'Artículo literal', 'norma_id': 'n'}}
        b = {'_id': 'b', '_source': {'texto': 'Otro'}}
        result = t.fusion_rrf([a, b], [a])
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result[0]['score'], 2 / 61)
        self.assertEqual(result[0]['fragmento'], 'Artículo literal')
        self.assertIn('texto', a['_source'])

    @patch.object(t, 'embed_query', return_value=[0.1])
    @patch.object(t, '_buscar', side_effect=[[], [], [{'norma_id': 'autonomica'}]])
    def test_escalation_keeps_topic_and_uses_rango(self, search, embed):
        result = t.buscar_normativa('ruidos', ' Basauri ', 'general')
        self.assertTrue(result['escalado'])
        self.assertEqual([x['rango'] for x in result['intentos']], ['municipal', 'foral', 'autonomico'])
        filters = search.call_args.args[2]
        self.assertIn({'term': {'rango': 'autonomico'}}, filters)
        self.assertIn({'term': {'municipio': 'general'}}, filters)
        self.assertIn({'term': {'ambito': 'general'}}, filters)
        embed.assert_called_once()

    @patch.object(t, 'embed_query', return_value=[0.1])
    @patch.object(t, '_buscar', return_value=[])
    def test_no_coverage(self, search, embed):
        result = t.buscar_normativa('viajes a Marte', 'Bilbao')
        self.assertEqual(result['fuentes'], [])
        self.assertEqual(len(result['intentos']), 4)
        self.assertFalse(result['escalado'])

    @patch.object(t, 'get_settings', return_value=SimpleNamespace(es_index='test', search_candidates=50, search_size=6))
    @patch.object(t, 'get_es')
    def test_knn_alone_does_not_claim_coverage(self, get_es, settings):
        get_es.return_value.search.return_value = {'hits': {'hits': []}}
        self.assertEqual(t._buscar('inexistente', [0.1], []), [])
        get_es.return_value.search.assert_called_once()

    @patch.object(t, 'get_settings', return_value=SimpleNamespace(es_index='test', search_candidates=50, search_size=6))
    @patch.object(t, 'get_es')
    def test_incidental_antenna_mentions_require_specific_title(self, get_es, settings):
        hit = {'_id': 'a', '_source': {'texto': 'Artículo literal'}}
        get_es.return_value.search.return_value = {'hits': {'hits': [hit]}}
        result = t._buscar('antenas de telefonía', [0.1], [])
        calls = get_es.return_value.search.call_args_list
        title_filter = calls[0].kwargs['query']['bool']['filter'][0]
        self.assertIn('titulo_norma', title_filter['match'])
        self.assertEqual(calls[1].kwargs['knn']['filter']['bool']['filter'][0], title_filter)
        self.assertEqual(result[0]['fragmento'], 'Artículo literal')

    @patch.object(t, 'get_pg')
    def test_sql_parameterized(self, get_pg):
        conn = get_pg.return_value.__enter__.return_value
        conn.execute.return_value.fetchall.return_value = []
        attack = "Bilbao'; DROP TABLE normas; --"
        t.consultar_catalogo_sql(attack)
        sql, params = conn.execute.call_args.args
        self.assertNotIn('DROP TABLE', sql)
        self.assertEqual(params, (t.normalizar(attack),))

    @patch.object(t, 'get_settings', return_value=SimpleNamespace(es_index='test'))
    @patch.object(t, 'get_es')
    def test_statistics_paginate_and_count_norms_not_chunks(self, get_es, settings):
        key = {'municipio': 'bilbao', 'ambito': 'fiscal', 'vigencia': 'vigente', 'norma_id': 'a'}
        get_es.return_value.search.side_effect = [
            {'aggregations': {'catalogo': {'buckets': [{'key': key, 'doc_count': 17}], 'after_key': key}}},
            {'aggregations': {'catalogo': {'buckets': [{'key': dict(key, norma_id='b'), 'doc_count': 8}]}}},
        ]
        result = t.estadisticas_normativa('Bilbao')
        self.assertEqual(result['total_normas'], 2)
        self.assertEqual(result['total_fragmentos'], 25)
        self.assertEqual(result['grupos'][0]['normas'], 2)
        self.assertEqual(get_es.return_value.search.call_args.kwargs['aggs']['catalogo']['composite']['after'], key)


if __name__ == '__main__':
    unittest.main()
