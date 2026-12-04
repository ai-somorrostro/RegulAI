import unittest

from app.tools_es import fusion_rrf


def hit(document_id, article):
    return {
        '_id': f'{document_id}-{article}',
        '_source': {
            'norma_id': document_id,
            'titulo_norma': document_id,
            'articulo': f'Artículo {article}',
            'chunk_id': f'{document_id}-{article}',
            'texto': f'Fragmento {document_id}-{article}',
        },
    }


class FusionRRFTests(unittest.TestCase):
    def test_spreads_the_top_context_across_documents(self):
        ranking = [hit('norma-a', article) for article in range(1, 10)]
        ranking += [hit('norma-b', article) for article in range(1, 3)]
        ranking += [hit('norma-c', 1)]

        result = fusion_rrf(ranking, size=6)

        self.assertEqual(
            ['norma-a-1', 'norma-a-2', 'norma-b-1'],
            [source['chunk_id'] for source in result[:3]],
        )
        self.assertEqual({'norma-a', 'norma-b'}, {source['norma_id'] for source in result[:3]})

    def test_fills_with_multiple_chunks_when_only_one_document_is_available(self):
        result = fusion_rrf([hit('norma-a', article) for article in range(1, 4)], size=6)

        self.assertEqual(3, len(result))
        self.assertEqual(['norma-a-1', 'norma-a-2', 'norma-a-3'],
                         [source['chunk_id'] for source in result])

    def test_does_not_promote_a_hit_outside_the_candidate_window(self):
        ranking = [hit('norma-a', article) for article in range(1, 10)]
        ranking.append(hit('resultado-muy-bajo', 1))

        result = fusion_rrf(ranking, size=3)

        self.assertEqual(['norma-a-1', 'norma-a-2', 'norma-a-3'],
                         [source['norma_id'] + '-' + source['articulo'].split()[-1]
                          for source in result])
        self.assertNotIn('resultado-muy-bajo', {source['norma_id'] for source in result})

    def test_merges_duplicate_chunks_from_both_rankings(self):
        bm25 = [hit('norma-a', 1), hit('norma-a', 2), hit('norma-b', 1)]
        semantic = [hit('norma-a', 1), hit('norma-b', 1)]

        result = fusion_rrf(bm25, semantic, size=6)

        chunk_ids = [source['chunk_id'] for source in result]
        self.assertEqual(1, chunk_ids.count('norma-a-1'))
        self.assertGreater(result[0]['score'], result[1]['score'])


if __name__ == '__main__':
    unittest.main()
