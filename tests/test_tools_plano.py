"""Tests unitarios para app.tools_plano y registro de herramientas en app.agent."""
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from PIL import Image

from app import agent, tools_plano


def test_anotar_plano_y_seguridad_id(tmp_path, monkeypatch):
    monkeypatch.setattr(tools_plano, 'get_settings', lambda: SimpleNamespace(uploads_dir=tmp_path))
    img_id = 'planotest1234'
    src_path = tmp_path / f'{img_id}.png'
    Image.new('RGB', (1000, 800), (255, 255, 255)).save(src_path)

    res = tools_plano.anotar_plano(img_id, [
        {'tipo': 'rectangulo', 'bbox': [100, 100, 400, 300], 'color': '#ef4444', 'etiqueta': 'Zona A'},
        {'tipo': 'resaltado', 'bbox': [450, 100, 700, 300], 'color': '#3b82f6', 'etiqueta': 'Retranqueo'},
        {'tipo': 'circulo', 'punto': [250, 550], 'radio': 60, 'color': '#10b981', 'etiqueta': 'Pilar'},
        {'tipo': 'flecha', 'desde': [500, 600], 'hasta': [650, 500], 'color': '#f59e0b', 'etiqueta': 'Acceso'},
        {'tipo': 'texto', 'punto': [100, 700], 'color': '#111827', 'etiqueta': 'Cota 3.0m'},
    ])
    out_path = tmp_path / f"{res['output_id']}.png"
    assert out_path.is_file()
    with Image.open(out_path) as out:
        assert out.size == (1000, 800)
    assert res['anotaciones_aplicadas'] == 5

    with pytest.raises(ValueError, match='image_id_invalido'):
        tools_plano.resolver_imagen('../etc/passwd')


def test_analizar_plano_reescalado_y_coordenadas(tmp_path, monkeypatch):
    monkeypatch.setattr(tools_plano, 'get_settings',
                        lambda: SimpleNamespace(uploads_dir=tmp_path, vlm_model='Qwen/Qwen2.5-VL-7B-Instruct-AWQ'))
    img_id = 'planogrande1234'
    Image.new('RGB', (3000, 2000), (240, 240, 240)).save(tmp_path / f'{img_id}.png')

    fake_vlm = MagicMock()
    fake_vlm.chat.completions.create.return_value = SimpleNamespace(choices=[
        SimpleNamespace(message=SimpleNamespace(content='''```json
{"analisis": "Se observa fachada principal de 12 m.", "elementos": [{"etiqueta": "Fachada", "bbox_norm": [100, 200, 500, 400], "punto_norm": [300, 300]}]}
```'''))
    ])
    monkeypatch.setattr(tools_plano, 'get_vlm', lambda: fake_vlm)

    res = tools_plano.analizar_plano(img_id, '¿Qué mide la fachada?')
    assert res['dimensiones_originales'] == {'ancho': 3000, 'alto': 2000}
    assert '12 m' in res['analisis']
    assert res['elementos'][0]['bbox_px'] == [300, 400, 1500, 800]
    assert res['elementos'][0]['punto_px'] == [900, 600]


def test_agent_registro_herramientas_y_collect():
    names = {t['function']['name'] for t in agent.TOOLS}
    assert {'analizar_plano', 'anotar_plano', 'buscar_normativa'}.issubset(names)
    sources, budget = {}, [8500]
    ids = agent._collect({'image_id': 'abc12345', 'analisis': 'Plano de planta', 'elementos': []}, sources, budget)
    assert ids == ['F1']
    assert sources['F1'].origen == 'plano'
