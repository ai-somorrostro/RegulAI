"""Herramientas de visión (VLM) y anotación determinista sobre planos y esquemas."""
import base64
import json
import math
import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

from PIL import Image, ImageColor, ImageDraw, ImageFont

from app.config import get_settings, get_vlm

_VALID_ID = re.compile(r'^[a-zA-Z0-9_-]{8,64}$')
_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')
_MAX_VISION_SIDE = 1536
_GRID_COLS = 12
_GRID_ROWS = 8
_CELL_RE = re.compile(r'^([A-Za-z]+)(\d+)$')

_VLM_PROMPT = '''Analiza el plano o esquema técnico adjunto para responder a la consulta del usuario.
La imagen tiene superpuesta una cuadrícula gris semitransparente con celdas A1..L8 (columnas A..L de izquierda a derecha, filas 1..8 de arriba a abajo).
Responde ÚNICAMENTE con JSON válido con esta estructura exacta:
{
  "analisis": "Explicación clara y precisa de lo que se observa en el plano respecto a la consulta (incluyendo textos, cotas o símbolos legibles, sin mencionar la cuadrícula).",
  "elementos": [
    {
      "etiqueta": "Nombre corto del elemento o zona",
      "celdas": ["F2", "G2", "H2", "F3", "G3", "H3"]
    }
  ]
}
Reglas para "celdas":
- Lista TODAS las celdas de la cuadrícula que cubren el elemento o estancia completa (todo su ancho y todo su alto, incluyendo todas las filas que ocupa).
- Si no aplica ningún elemento para marcar, devuelve "elementos": [].'''


def _uploads_dir() -> Path:
    directory = get_settings().uploads_dir
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def resolver_imagen(image_id: str) -> Path:
    """Resuelve un image_id seguro dentro de uploads_dir."""
    if not _VALID_ID.fullmatch(image_id or ''):
        raise ValueError('image_id_invalido')
    base = _uploads_dir()
    for ext in _EXTENSIONS:
        candidate = base / f'{image_id}{ext}'
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f'Plano no encontrado: {image_id}')


def _parse_vlm_json(content: str) -> dict:
    raw = (content or '').strip()
    if '{' in raw and '}' in raw:
        raw = raw[raw.find('{'):raw.rfind('}') + 1]
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and 'analisis' in data:
            return data
    except json.JSONDecodeError:
        pass
    return {'analisis': (content or '').strip(), 'elementos': []}


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def _norm_to_px_bbox(coords, width: int, height: int) -> list[int] | None:
    if not isinstance(coords, (list, tuple)) or len(coords) != 4:
        return None
    x1, y1, x2, y2 = [int(round(float(c))) for c in coords]
    px1 = _clamp(round(min(x1, x2) * width / 1000), 0, width - 1)
    py1 = _clamp(round(min(y1, y2) * height / 1000), 0, height - 1)
    px2 = _clamp(round(max(x1, x2) * width / 1000), 0, width - 1)
    py2 = _clamp(round(max(y1, y2) * height / 1000), 0, height - 1)
    return [px1, py1, px2, py2]


def _norm_to_px_point(coords, width: int, height: int) -> list[int] | None:
    if not isinstance(coords, (list, tuple)) or len(coords) != 2:
        return None
    x, y = [int(round(float(c))) for c in coords]
    return [_clamp(round(x * width / 1000), 0, width - 1),
            _clamp(round(y * height / 1000), 0, height - 1)]


def _scale_px_bbox(coords, sent_w: int, sent_h: int, orig_w: int, orig_h: int) -> list[int] | None:
    if not isinstance(coords, (list, tuple)) or len(coords) != 4:
        return None
    x1, y1, x2, y2 = [float(c) for c in coords]
    sx, sy = orig_w / max(1, sent_w), orig_h / max(1, sent_h)
    return [
        _clamp(round(min(x1, x2) * sx), 0, orig_w - 1),
        _clamp(round(min(y1, y2) * sy), 0, orig_h - 1),
        _clamp(round(max(x1, x2) * sx), 0, orig_w - 1),
        _clamp(round(max(y1, y2) * sy), 0, orig_h - 1),
    ]


def _scale_px_point(coords, sent_w: int, sent_h: int, orig_w: int, orig_h: int) -> list[int] | None:
    if not isinstance(coords, (list, tuple)) or len(coords) != 2:
        return None
    x, y = [float(c) for c in coords]
    return [
        _clamp(round(x * orig_w / max(1, sent_w)), 0, orig_w - 1),
        _clamp(round(y * orig_h / max(1, sent_h)), 0, orig_h - 1),
    ]


def _parse_cell(cell: str) -> tuple[int, int] | None:
    m = _CELL_RE.fullmatch(str(cell or '').strip())
    if not m:
        return None
    col = ord(m.group(1).upper()[0]) - ord('A')
    row = int(m.group(2)) - 1
    if not (0 <= col < _GRID_COLS and 0 <= row < _GRID_ROWS):
        return None
    return col, row


def _cells_to_bbox(celdas, width: int, height: int) -> list[int] | None:
    """Convierte una lista de celdas ['F2', 'G2', 'F3', 'G3'] o 'F2:G3' a [x1, y1, x2, y2]."""
    if isinstance(celdas, str):
        celdas = [c.strip() for c in re.split(r'[:,;\s]+', celdas) if c.strip()]
    if not isinstance(celdas, (list, tuple)) or not celdas:
        return None
    parsed = [p for c in celdas if (p := _parse_cell(c)) is not None]
    if not parsed:
        return None
    c1 = min(p[0] for p in parsed)
    r1 = min(p[1] for p in parsed)
    c2 = max(p[0] for p in parsed)
    r2 = max(p[1] for p in parsed)
    cw, ch = width / _GRID_COLS, height / _GRID_ROWS
    return [
        _clamp(round(c1 * cw), 0, width - 1),
        _clamp(round(r1 * ch), 0, height - 1),
        _clamp(round((c2 + 1) * cw), 0, width - 1),
        _clamp(round((r2 + 1) * ch), 0, height - 1),
    ]


def _overlay_grid(img: Image.Image) -> Image.Image:
    """Superpone una cuadrícula gris semitransparente A1..L8 solo sobre la copia enviada al VLM."""
    base = img.convert('RGBA')
    w, h = base.size
    overlay = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    cw, ch = w / _GRID_COLS, h / _GRID_ROWS
    font = _load_font(max(14, round(min(cw, ch) * 0.22)))
    for c in range(1, _GRID_COLS):
        x = round(c * cw)
        draw.line([(x, 0), (x, h)], fill=(120, 120, 120, 95), width=1)
    for r in range(1, _GRID_ROWS):
        y = round(r * ch)
        draw.line([(0, y), (w, y)], fill=(120, 120, 120, 95), width=1)
    for r in range(_GRID_ROWS):
        for c in range(_GRID_COLS):
            draw.text((round(c * cw) + 5, round(r * ch) + 4), f'{chr(65 + c)}{r + 1}',
                      fill=(90, 90, 90, 175), font=font)
    return Image.alpha_composite(base, overlay).convert('RGB')


def _encode_for_vlm(path: Path) -> tuple[str, int, int, int, int]:
    """Abre la imagen, reescala si supera _MAX_VISION_SIDE y añade cuadrícula A1..L8."""
    with Image.open(path) as img:
        orig_w, orig_h = img.size
        rgb = img.convert('RGB')
        if max(orig_w, orig_h) > _MAX_VISION_SIDE:
            rgb.thumbnail((_MAX_VISION_SIDE, _MAX_VISION_SIDE), Image.Resampling.LANCZOS)
        sent_w, sent_h = rgb.size
        gridded = _overlay_grid(rgb)
        buf = BytesIO()
        gridded.save(buf, format='PNG')
        b64 = base64.b64encode(buf.getvalue()).decode('ascii')
    return f'data:image/png;base64,{b64}', orig_w, orig_h, sent_w, sent_h


def analizar_plano(image_id: str, pregunta: str) -> dict:
    """Consulta al VLM (:8001) sobre un plano y devuelve análisis + coordenadas en píxeles."""
    pregunta = (pregunta or '').strip()
    if not pregunta:
        raise ValueError('La pregunta sobre el plano no puede estar vacía')
    path = resolver_imagen(image_id)
    data_url, orig_w, orig_h, sent_w, sent_h = _encode_for_vlm(path)
    settings = get_settings()
    completion = get_vlm().chat.completions.create(
        model=settings.vlm_model,
        messages=[
            {'role': 'system', 'content': _VLM_PROMPT},
            {'role': 'user', 'content': [
                {'type': 'text', 'text': f'Imagen de {sent_w}x{sent_h} píxeles. Consulta: {pregunta}'},
                {'type': 'image_url', 'image_url': {'url': data_url}},
            ]},
        ],
        temperature=0,
        max_tokens=1000,
    )
    parsed = _parse_vlm_json(completion.choices[0].message.content or '')
    elementos = []
    for item in (parsed.get('elementos') or [])[:20]:
        if not isinstance(item, dict):
            continue
        bbox_px = _cells_to_bbox(item.get('celdas'), orig_w, orig_h)
        if bbox_px is None:
            raw_bbox = item.get('bbox_2d') if item.get('bbox_2d') is not None else item.get('bbox_px')
            if raw_bbox is not None:
                bbox_px = _scale_px_bbox(raw_bbox, sent_w, sent_h, orig_w, orig_h)
            else:
                bbox_px = _norm_to_px_bbox(item.get('bbox_norm'), orig_w, orig_h)
        if item.get('punto_px') is not None:
            punto_px = _scale_px_point(item.get('punto_px'), sent_w, sent_h, orig_w, orig_h)
        else:
            punto_px = _norm_to_px_point(item.get('punto_norm'), orig_w, orig_h)
        if not punto_px and bbox_px:
            punto_px = [(bbox_px[0] + bbox_px[2]) // 2, (bbox_px[1] + bbox_px[3]) // 2]
        elementos.append({
            'etiqueta': str(item.get('etiqueta', '')).strip()[:120],
            'bbox_px': bbox_px,
            'punto_px': punto_px,
        })
    return {
        'image_id': image_id,
        'dimensiones_originales': {'ancho': orig_w, 'alto': orig_h},
        'analisis': str(parsed.get('analisis', '')).strip(),
        'elementos': elementos,
    }


def _parse_color(color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    try:
        r, g, b = ImageColor.getrgb(color or '#ef4444')[:3]
    except ValueError:
        r, g, b = (239, 68, 68)
    return (r, g, b, alpha)


def _load_font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _draw_label(draw: ImageDraw.ImageDraw, pos: tuple[int, int], text: str,
                bg_rgba: tuple[int, int, int, int], font, max_w: int, max_h: int):
    if not text:
        return
    box = draw.textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    pad_x, pad_y = 6, 4
    x = _clamp(pos[0], 0, max(0, max_w - tw - 2 * pad_x))
    y = _clamp(pos[1], 0, max(0, max_h - th - 2 * pad_y))
    draw.rectangle([x, y, x + tw + 2 * pad_x, y + th + 2 * pad_y], fill=bg_rgba)
    draw.text((x + pad_x, y + pad_y - box[1]), text, fill=(255, 255, 255, 255), font=font)


def _draw_arrow(draw: ImageDraw.ImageDraw, start: tuple[int, int], end: tuple[int, int],
                color_rgba: tuple[int, int, int, int], width: int):
    draw.line([start, end], fill=color_rgba, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    head_len = max(12, width * 4)
    spread = math.pi / 7
    p1 = (end[0] - head_len * math.cos(angle - spread), end[1] - head_len * math.sin(angle - spread))
    p2 = (end[0] - head_len * math.cos(angle + spread), end[1] - head_len * math.sin(angle + spread))
    draw.polygon([end, p1, p2], fill=color_rgba)


def anotar_plano(image_id: str, anotaciones: list[dict]) -> dict:
    """Dibuja anotaciones vectoriales/Pillow sobre una copia a resolución original del plano."""
    if not anotaciones:
        raise ValueError('Se requiere al menos una anotación')
    path = resolver_imagen(image_id)
    with Image.open(path) as src:
        base = src.convert('RGBA')
    width, height = base.size
    overlay = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    stroke = max(3, round(min(width, height) / 300))
    font = _load_font(max(14, round(min(width, height) / 48)))

    applied = 0
    for ann in anotaciones[:30]:
        tipo = ann.get('tipo')
        solid = _parse_color(ann.get('color', '#ef4444'), 245)
        fill_soft = _parse_color(ann.get('color', '#ef4444'), 70)
        label = (ann.get('etiqueta') or '').strip()
        bbox = ann.get('bbox')
        punto = ann.get('punto')

        if tipo in ('rectangulo', 'resaltado') and bbox and len(bbox) == 4:
            x1, y1, x2, y2 = [_clamp(int(bbox[0]), 0, width - 1), _clamp(int(bbox[1]), 0, height - 1),
                              _clamp(int(bbox[2]), 0, width - 1), _clamp(int(bbox[3]), 0, height - 1)]
            box = [min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)]
            if tipo == 'resaltado':
                draw.rectangle(box, fill=fill_soft, outline=solid, width=stroke)
            else:
                draw.rectangle(box, outline=solid, width=stroke)
            _draw_label(draw, (box[0], max(0, box[1] - stroke - 26)), label, solid, font, width, height)
            applied += 1
        elif tipo == 'circulo':
            if bbox and len(bbox) == 4:
                box = [_clamp(int(bbox[0]), 0, width - 1), _clamp(int(bbox[1]), 0, height - 1),
                       _clamp(int(bbox[2]), 0, width - 1), _clamp(int(bbox[3]), 0, height - 1)]
                box = [min(box[0], box[2]), min(box[1], box[3]), max(box[0], box[2]), max(box[1], box[3])]
            elif punto and len(punto) == 2:
                cx, cy = _clamp(int(punto[0]), 0, width - 1), _clamp(int(punto[1]), 0, height - 1)
                r = max(12, int(ann.get('radio') or round(min(width, height) / 28)))
                box = [_clamp(cx - r, 0, width - 1), _clamp(cy - r, 0, height - 1),
                       _clamp(cx + r, 0, width - 1), _clamp(cy + r, 0, height - 1)]
            else:
                continue
            draw.ellipse(box, outline=solid, width=stroke)
            _draw_label(draw, (box[0], max(0, box[1] - stroke - 26)), label, solid, font, width, height)
            applied += 1
        elif tipo == 'flecha' and ann.get('desde') and ann.get('hasta'):
            p_from = (_clamp(int(ann['desde'][0]), 0, width - 1), _clamp(int(ann['desde'][1]), 0, height - 1))
            p_to = (_clamp(int(ann['hasta'][0]), 0, width - 1), _clamp(int(ann['hasta'][1]), 0, height - 1))
            _draw_arrow(draw, p_from, p_to, solid, stroke)
            _draw_label(draw, p_from, label, solid, font, width, height)
            applied += 1
        elif tipo == 'texto' and (punto or bbox):
            anchor = (int(punto[0]), int(punto[1])) if punto and len(punto) == 2 else (int(bbox[0]), int(bbox[1]))
            _draw_label(draw, anchor, label or 'Marca', solid, font, width, height)
            applied += 1

    if not applied:
        raise ValueError('Ninguna anotación válida para dibujar')

    output_id = uuid4().hex
    out_path = _uploads_dir() / f'{output_id}.png'
    Image.alpha_composite(base, overlay).convert('RGB').save(out_path, format='PNG')
    return {
        'output_id': output_id,
        'image_id_origen': image_id,
        'anotaciones_aplicadas': applied,
        'dimensiones': {'ancho': width, 'alto': height},
    }
