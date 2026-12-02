"""Prueba real: python -m scripts.smoke_block1. No imprime credenciales."""
import json
from app.config import get_llm, get_settings
from app.tools_es import (buscar_normativa, comparar_municipios,
                          estadisticas_normativa, consultar_catalogo_sql)


def main():
    llm, settings = get_llm(), get_settings()
    assert settings.vllm_model in [m.id for m in llm.models.list().data]
    completion = llm.chat.completions.create(
        model=settings.vllm_model,
        messages=[{'role': 'user', 'content': 'Usa estadisticas_normativa para contar las normas de Bilbao.'}],
        tools=[{'type': 'function', 'function': {
            'name': 'estadisticas_normativa', 'description': 'Cuenta las normas de un municipio',
            'parameters': {'type': 'object', 'properties': {'municipio': {'type': 'string'}},
                           'required': ['municipio']}}}],
        tool_choice='auto', temperature=0, max_tokens=256,
        extra_body={'chat_template_kwargs': {'enable_thinking': False}},
    )
    calls = completion.choices[0].message.tool_calls
    assert calls and calls[0].function.name == 'estadisticas_normativa'
    assert json.loads(calls[0].function.arguments)['municipio'].lower() == 'bilbao'
    search = buscar_normativa('antenas de telefonía', 'Bilbao', 'antenas')
    assert search['fuentes'], 'Búsqueda sin fuentes'
    noise = buscar_normativa('contaminación acústica ruido', 'Basauri')
    assert noise['fuentes'] and noise['escalado'], 'Basauri debería escalar para ruido'
    comparison = comparar_municipios('antenas de telefonía', 'Bilbao', 'Muskiz')
    assert all(comparison[k]['fuentes'] for k in ('municipio_a', 'municipio_b'))
    stats = estadisticas_normativa('Bilbao')
    catalog = consultar_catalogo_sql('Bilbao')
    assert stats['total_normas'] == len(catalog['normas']) > 0
    assert comparison['municipio_b']['escalado'], 'Muskiz debería escalar para antenas'
    print(json.dumps({'vllm': 'OK', 'tool_calling': 'OK',
                      'buscar_normativa': len(search['fuentes']),
                      'comparar_municipios': {k: v['intentos'] for k, v in comparison.items()},
                      'estadisticas_normativa': stats,
                      'consultar_catalogo_sql': len(catalog['normas'])}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
