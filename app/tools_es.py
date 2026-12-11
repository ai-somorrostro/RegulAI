"""Herramientas RAG sobre el esquema de ingesta. Los scores son RRF, no probabilidades."""
import unicodedata
from functools import lru_cache

from app.config import embed_query, get_es, get_pg, get_settings

FIELDS = ['chunk_id', 'norma_id', 'titulo_norma', 'articulo', 'boletin', 'vigencia',
          'fuente_url', 'texto', 'municipio', 'ambito', 'rango', 'fecha_publicacion']
AMBITOS = {'construccion', 'eventos_via_publica', 'fiscal', 'antenas', 'estetica', 'general'}



@lru_cache
def keyword_fields():
    s = get_settings()
    mappings = get_es().indices.get_mapping(index=s.es_index)
    resolved = {}
    for mapping in mappings.values():
        properties = mapping['mappings']['properties']
        for field in ('municipio', 'ambito', 'rango', 'vigencia', 'norma_id'):
            spec = properties[field]
            name = field if spec['type'] == 'keyword' else field + '.keyword'
            if spec['type'] != 'keyword' and spec.get('fields', {}).get('keyword', {}).get('type') != 'keyword':
                raise ValueError(f'Campo sin keyword: {field}')
            if field in resolved and resolved[field] != name:
                raise ValueError(f'Mappings incompatibles para {field}')
            resolved[field] = name
    return resolved


def keyword_field(field):
    return keyword_fields()[field]


def normalizar(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.strip().lower())
                   if not unicodedata.combining(c))


def fusion_rrf(*rankings, size=6, max_per_document=2):
    scores, docs = {}, {}
    for ranking in rankings:
        for rank, hit in enumerate(ranking, 1):
            key = hit['_id']
            docs[key] = hit['_source']
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)

    ranked = sorted(scores, key=lambda k: (-scores[k], k))
    # Diversifica cerca de los primeros resultados, sin promover hits muy inferiores.
    candidate_window = ranked[:max(size, size * 3)]
    selected, counts = [], {}
    for key in candidate_window:
        doc = docs[key]
        document_id = doc.get('norma_id') or doc.get('titulo_norma') or key
        if counts.get(document_id, 0) >= max_per_document:
            continue
        selected.append(key)
        counts[document_id] = counts.get(document_id, 0) + 1
        if len(selected) == size:
            break

    # Si hay pocas normas distintas, completa el tamaño con los mejores fragmentos restantes.
    if len(selected) < size:
        selected_ids = set(selected)
        for key in candidate_window:
            if key not in selected_ids:
                selected.append(key)
                if len(selected) == size:
                    break

    result = []
    for key in selected:
        doc = dict(docs[key])
        doc['fragmento'] = doc.pop('texto', '')
        doc['score'] = scores[key]
        result.append(doc)
    return result


def _buscar(pregunta, vector, filters):
    es, s = get_es(), get_settings()
    # Una mención en un PGOU o una tasa no equivale a una ordenanza propia.
    # Para estos temas conocidos exigimos además una norma de título específico.
    normalized = normalizar(pregunta)
    title_topic = None
    if any(word in normalized for word in ('antena', 'telefonia', 'telecomunicacion', 'radioelectric')):
        title_topic = 'antenas telefonia telefonía telecomunicaciones radioelectricas radioeléctricas'
    elif any(word in normalized for word in ('ruido', 'acustic', 'sonor')):
        title_topic = 'ruido ruidos acustica acústica sonoras'
    if title_topic:
        filters = [*filters, {'match': {'titulo_norma': {'query': title_topic}}}]
    lexical = {'bool': {'filter': filters, 'must': [{'multi_match': {
        'query': pregunta, 'fields': ['titulo_norma^3', 'articulo^2', 'texto'],
        'minimum_should_match': '50%'}}]}}
    bm25 = es.search(index=s.es_index, query=lexical, size=s.search_candidates,
                     source=FIELDS)['hits']['hits']
    # kNN siempre devuelve vecinos: no usar su mera existencia como prueba de cobertura.
    if not bm25:
        return []
    semantic = es.search(index=s.es_index, knn={
        'field': 'embedding', 'query_vector': vector, 'k': s.search_candidates,
        'num_candidates': max(100, s.search_candidates),
        'filter': {'bool': {'filter': filters}}},
        size=s.search_candidates, source=FIELDS)['hits']['hits']
    return fusion_rrf(bm25, semantic, size=s.search_size)


def buscar_normativa(pregunta, municipio=None, ambito=None):
    """Búsqueda híbrida con escalado por falta de coincidencia léxica (heurística).

    La ausencia de resultados no acredita que una ordenanza no exista. La vigencia
    devuelta procede del catálogo ingerido, no de una verificación del boletín en vivo.
    """
    pregunta = pregunta.strip()
    if not pregunta or len(pregunta) > 4000:
        raise ValueError('La pregunta debe tener entre 1 y 4000 caracteres')
    municipality = normalizar(municipio) if municipio else None
    topic = normalizar(ambito) if ambito else None
    if topic and topic not in AMBITOS:
        raise ValueError(f'Ámbito desconocido: {topic}')
    base = [{'term': {keyword_field('ambito'): topic}}] if topic else []
    vector = embed_query(pregunta)
    levels = ['municipal', 'foral', 'autonomico', 'estatal'] if municipality and municipality != 'general' else [None]
    attempts = []
    for level in levels:
        filters = list(base)
        if level:
            filters += [{'term': {keyword_field('rango'): level}}, {'term': {
                keyword_field('municipio'): municipality if level == 'municipal' else 'general'}}]
        elif municipality:
            filters.append({'term': {keyword_field('municipio'): municipality}})
        docs = _buscar(pregunta, vector, filters)
        attempts.append({'rango': level or 'todos', 'resultados': len(docs)})
        if docs:
            break
    return {'fuentes': docs, 'municipio': municipality, 'ambito': topic,
            'escalado': bool(docs and level in ('foral', 'autonomico', 'estatal')),
            'intentos': attempts, 'criterio_cobertura': 'coincidencia_lexica_heuristica'}


def estadisticas_normativa(municipio=None):
    # Una norma tiene muchos chunks: composite permite deduplicar exactamente,
    # sin contar artículos como normas ni usar cardinalidad aproximada.
    es, s = get_es(), get_settings()
    query = {'term': {keyword_field('municipio'): normalizar(municipio)}} if municipio else {'match_all': {}}
    sources = [{field: {'terms': {'field': keyword_field(field)}}}
               for field in ('municipio', 'ambito', 'vigencia', 'norma_id')]
    after, counts, norms, chunks = None, {}, set(), 0
    while True:
        composite = {'size': 1000, 'sources': sources}
        if after:
            composite['after'] = after
        agg = es.search(index=s.es_index, size=0, query=query,
                        aggs={'catalogo': {'composite': composite}})['aggregations']['catalogo']
        for bucket in agg['buckets']:
            key = bucket['key']
            group = tuple(key[f] for f in ('municipio', 'ambito', 'vigencia'))
            counts[group] = counts.get(group, 0) + 1
            norms.add(key['norma_id'])
            chunks += bucket['doc_count']
        after = agg.get('after_key')
        if not after or not agg['buckets']:
            break
    return {'total_normas': len(norms), 'total_fragmentos': chunks,
            'grupos': [dict(zip(('municipio', 'ambito', 'vigencia'), key), normas=n)
                       for key, n in sorted(counts.items())]}


def consultar_catalogo_sql(municipio):
    with get_pg() as conn:
        rows = conn.execute('''SELECT norma_id, titulo_norma, municipio, ambito, rango,
            vigencia, fecha_publicacion, boletin, fuente_url FROM normas
            WHERE municipio = %s ORDER BY titulo_norma''', (normalizar(municipio),)).fetchall()
    return {'normas': [{k: v.isoformat() if hasattr(v, 'isoformat') else v
                        for k, v in row.items()} for row in rows],
            'origen': 'catalogo_ingestado', 'verificacion_boletin_en_vivo': False}
