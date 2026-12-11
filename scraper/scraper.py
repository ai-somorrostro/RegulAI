"""Motor de adquisición cortés, detección de cambios por SHA-256 y registro de logs.
Sirve para vigilar fuentes normativas web, evitar descargas duplicadas y preparar eventos."""

import argparse
import hashlib
import json
import os
import re
import sqlite3
import time
import unicodedata
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
import yaml

RAIZ_PROYECTO = Path(__file__).resolve().parents[1]
RUTA_FUENTES = Path(__file__).resolve().parent / "fuentes.yaml"
RUTA_DB = Path(__file__).resolve().parent / "state.db"
RUTA_RAW = RAIZ_PROYECTO / "data" / "raw"
RUTA_GEO = RAIZ_PROYECTO / "data" / "geo"
RUTA_LOGS_DEFECTO = RAIZ_PROYECTO / "logs"

EVENTOS_VALIDOS = {
    "run_start",
    "robots_ok",
    "robots_blocked",
    "fetch_ok",
    "fetch_error",
    "not_modified",
    "doc_new",
    "doc_changed",
    "doc_downloaded",
    "geo_new_version",
    "event_published",
    "outbox_queued",
    "run_end",
}


def ahora_iso() -> str:
    """Devuelve la marca temporal ISO-8601 con milisegundos y zona horaria local."""
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def obtener_user_agent(config: dict) -> str:
    """Construye el User-Agent cortés usando la variable SCRAPER_CONTACT_EMAIL."""
    email = os.getenv("SCRAPER_CONTACT_EMAIL", "contacto@regulai.local").strip()
    plantilla = config.get("user_agent", "RegulAI-Student-Scraper/0.1 (+contacto: {contact_email})")
    return plantilla.format(contact_email=email)


def cargar_fuentes(ruta_yaml: Path = RUTA_FUENTES) -> tuple[dict, list[str], list[dict]]:
    """Carga configuración global, palabras clave y fuentes desde fuentes.yaml."""
    with open(ruta_yaml, "r", encoding="utf-8") as fh:
        datos = yaml.safe_load(fh) or {}
    config = datos.get("config", {})
    palabras_globales = datos.get("palabras_clave", [])
    fuentes = datos.get("fuentes", [])
    return config, palabras_globales, fuentes


def abrir_bd(ruta_db: Path = RUTA_DB) -> sqlite3.Connection:
    """Abre la base SQLite de estado y crea las tablas documentos_vistos y outbox."""
    ruta_db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta_db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS documentos_vistos (
            source_id TEXT NOT NULL,
            url TEXT NOT NULL,
            etag TEXT,
            last_modified TEXT,
            sha256 TEXT NOT NULL,
            ruta_local TEXT NOT NULL,
            titulo TEXT,
            fecha_visto TEXT NOT NULL,
            PRIMARY KEY (source_id, url)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS outbox (
            event_id TEXT PRIMARY KEY,
            run_id TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            estado TEXT NOT NULL DEFAULT 'pendiente',
            intentos INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            sent_at TEXT
        )
        """
    )
    conn.commit()
    return conn


def _limpiar_valor_log(valor: str) -> str:
    """Sanea cadenas de texto para escribirlas entre comillas en una sola línea."""
    limpio = " ".join(str(valor).replace('"', "'").split())
    return limpio


def formatear_linea_log(
    level: str,
    run_id: str,
    source: str,
    municipio: str,
    event: str,
    url: str | None = None,
    status: int | None = None,
    bytes_descargados: int | None = None,
    duration_ms: int | None = None,
    items: int | None = None,
    msg: str | None = None,
) -> str:
    """Construye una línea de log clave=valor compatible con el filtro GROK de Logstash."""
    if event not in EVENTOS_VALIDOS:
        raise ValueError(f"Evento de log no permitido: {event}")

    partes = [
        ahora_iso(),
        f"level={level}",
        f"run_id={run_id}",
        f"source={source}",
        f"municipio={municipio}",
        f"event={event}",
    ]
    if url is not None:
        partes.append(f'url="{_limpiar_valor_log(url)}"')
    if status is not None:
        partes.append(f"status={int(status)}")
    if bytes_descargados is not None:
        partes.append(f"bytes={int(bytes_descargados)}")
    if duration_ms is not None:
        partes.append(f"duration_ms={int(duration_ms)}")
    if items is not None:
        partes.append(f"items={int(items)}")
    if msg is not None:
        partes.append(f'msg="{_limpiar_valor_log(msg)}"')
    return " ".join(partes)


def escribir_log(
    level: str,
    run_id: str,
    source: str,
    municipio: str,
    event: str,
    log_dir: Path | None = None,
    **campos,
) -> str:
    """Formatea y escribe una línea de log en SCRAPER_LOG_DIR/scraping.log."""
    linea = formatear_linea_log(level, run_id, source, municipio, event, **campos)
    carpeta = Path(log_dir) if log_dir else Path(os.getenv("SCRAPER_LOG_DIR", str(RUTA_LOGS_DEFECTO)))
    carpeta.mkdir(parents=True, exist_ok=True)
    with open(carpeta / "scraping.log", "a", encoding="utf-8") as fh:
        fh.write(linea + "\n")
    return linea


def normalizar_texto(texto: str) -> str:
    """Convierte a minúsculas y elimina tildes para comparar palabras clave sin fallos."""
    sin_tildes = unicodedata.normalize("NFKD", texto or "")
    solo_ascii = "".join(c for c in sin_tildes if not unicodedata.combining(c))
    return " ".join(solo_ascii.lower().split())


MUNICIPIOS_NOMBRES = {"bilbao", "bilbo", "barakaldo", "portugalete", "basauri", "muskiz"}


def detectar_palabras_clave(
    texto: str,
    palabras_globales: list[str],
    palabras_fuente: list[str] | None = None,
    excluir_municipios: bool = False,
) -> list[str]:
    """Devuelve las palabras clave que aparecen en el texto proporcionado."""
    texto_norm = normalizar_texto(texto)
    candidatas = list(dict.fromkeys((palabras_fuente or []) + list(palabras_globales)))
    if excluir_municipios:
        candidatas = [kw for kw in candidatas if normalizar_texto(kw) not in MUNICIPIOS_NOMBRES]
    return [kw for kw in candidatas if normalizar_texto(kw) in texto_norm]


def _es_reto_waf(respuesta: httpx.Response) -> bool:
    """Detecta páginas HTML de bloqueo JavaScript anti-bot (p. ej. WAF /TSPD/)."""
    ct = (respuesta.headers.get("content-type") or "").lower()
    if "html" not in ct:
        return False
    muestra = respuesta.text[:2000]
    return "/TSPD/" in muestra or 'window["bobcmn"]' in muestra


def _normalizar_robots_txt(contenido: str) -> list[str]:
    """Separa directivas pegadas en una sola línea para que RobotFileParser las lea bien."""
    texto = re.sub(
        r"(?<!\n)(?<![A-Za-z-])(User-agent:|Disallow:|Allow:|Sitemap:)",
        r"\n\1",
        contenido,
        flags=re.IGNORECASE,
    )
    return [linea.strip() for linea in texto.splitlines() if linea.strip()]


def _esperar_cortesia(dominio: str, dominio_ts: dict[str, float], espera_s: float) -> None:
    """Aplica la espera mínima obligatoria entre peticiones al mismo dominio."""
    ahora = time.monotonic()
    ultimo = dominio_ts.get(dominio)
    if ultimo is not None:
        restante = espera_s - (ahora - ultimo)
        if restante > 0:
            time.sleep(restante)


def peticion_cortes(
    client: httpx.Client,
    url: str,
    dominio_ts: dict[str, float],
    espera_s: float = 3.0,
    timeout_s: float = 20.0,
    max_reintentos: int = 3,
    etag: str | None = None,
    last_modified: str | None = None,
    contadores: dict[str, int] | None = None,
) -> tuple[httpx.Response | None, int, str | None]:
    """Ejecuta GET cortés con espera por dominio, ETag/304 y reintentos con backoff."""
    url_limpia = url.split("#", 1)[0]
    dominio = urlparse(url_limpia).netloc.lower()
    cabeceras = {}
    if etag:
        cabeceras["If-None-Match"] = etag
    if last_modified:
        cabeceras["If-Modified-Since"] = last_modified

    ultimo_error = None
    for intento in range(1, max_reintentos + 1):
        if contadores is not None:
            if contadores["peticiones"] >= contadores["max_peticiones"]:
                return None, 0, f"Limite de {contadores['max_peticiones']} peticiones alcanzado"
            contadores["peticiones"] += 1

        _esperar_cortesia(dominio, dominio_ts, espera_s)
        inicio = time.monotonic()
        try:
            resp = client.get(
                url_limpia,
                headers=cabeceras,
                timeout=timeout_s,
                follow_redirects=True,
            )
            dominio_ts[dominio] = time.monotonic()
            duracion_ms = int((dominio_ts[dominio] - inicio) * 1000)

            if resp.status_code in (429, 500, 502, 503, 504) and intento < max_reintentos:
                ultimo_error = f"HTTP {resp.status_code}"
                time.sleep(2 ** (intento - 1))
                continue

            if _es_reto_waf(resp):
                return resp, duracion_ms, "Bloqueo anti-bot JavaScript (/TSPD/)"

            return resp, duracion_ms, None
        except httpx.HTTPError as exc:
            dominio_ts[dominio] = time.monotonic()
            duracion_ms = int((dominio_ts[dominio] - inicio) * 1000)
            ultimo_error = str(exc)
            if intento < max_reintentos:
                time.sleep(2 ** (intento - 1))

    return None, 0, ultimo_error or "Error HTTP desconocido"


def comprobar_robots(
    client: httpx.Client,
    url: str,
    user_agent: str,
    cache_robots: dict[str, tuple[RobotFileParser | None, str | None]],
    dominio_ts: dict[str, float],
    espera_s: float = 3.0,
    timeout_s: float = 20.0,
    run_id: str | None = None,
    source: str = "",
    municipio: str = "",
    log_dir: Path | None = None,
) -> tuple[bool, str]:
    """Descarga/cachea robots.txt del dominio y verifica si la URL está permitida."""
    parsed = urlparse(url)
    dominio = parsed.netloc.lower()
    if dominio not in cache_robots:
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        resp, dur_ms, err = peticion_cortes(
            client,
            robots_url,
            dominio_ts,
            espera_s=espera_s,
            timeout_s=timeout_s,
            max_reintentos=2,
        )
        if err and (resp is None or _es_reto_waf(resp)):
            cache_robots[dominio] = (None, f"No accesible ({err})")
        elif resp is not None and resp.status_code == 200:
            rp = RobotFileParser()
            rp.parse(_normalizar_robots_txt(resp.text))
            cache_robots[dominio] = (rp, None)
        elif resp is not None and resp.status_code in (401, 403):
            cache_robots[dominio] = (None, f"HTTP {resp.status_code} en robots.txt")
        else:
            # 404 en robots.txt implica ausencia de restricciones según el estándar.
            rp = RobotFileParser()
            rp.parse([])
            cache_robots[dominio] = (rp, None)

    rp, motivo_bloqueo = cache_robots[dominio]
    if motivo_bloqueo is not None or rp is None:
        if run_id:
            escribir_log(
                "WARNING", run_id, source, municipio, "robots_blocked",
                log_dir=log_dir, url=url, msg=motivo_bloqueo or "robots.txt bloqueante",
            )
        return False, motivo_bloqueo or "robots.txt bloqueante"

    # Comprobamos tanto nuestro User-Agent como '*' para respetar bloqueos generales.
    permitido = rp.can_fetch(user_agent, url) and rp.can_fetch("*", url)
    if run_id:
        escribir_log(
            "INFO" if permitido else "WARNING",
            run_id,
            source,
            municipio,
            "robots_ok" if permitido else "robots_blocked",
            log_dir=log_dir,
            url=url,
            msg="Permitido por robots.txt" if permitido else "Bloqueado por robots.txt",
        )
    return permitido, "OK" if permitido else "Bloqueado por robots.txt"


def extraer_enlaces_html(html: str, url_base: str, selector: str) -> list[tuple[str, str]]:
    """Extrae pares (texto, url_absoluta) usando BeautifulSoup y un selector CSS."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    resultados = []
    vistas = set()
    for tag in soup.select(selector):
        href = tag.get("href")
        if not href:
            continue
        url_abs = urljoin(url_base, href.strip()).split("#", 1)[0]
        if not url_abs.startswith(("http://", "https://")) or url_abs in vistas:
            continue
        vistas.add(url_abs)
        titulo = " ".join(tag.get_text(" ", strip=True).split()) or tag.get("title") or Path(urlparse(url_abs).path).name
        resultados.append((titulo, url_abs))
    return resultados


def listar_documentos_web(
    client: httpx.Client,
    fuente: dict,
    cfg: dict,
    cache_robots: dict,
    dominio_ts: dict[str, float],
    run_id: str,
    contadores: dict[str, int],
    log_dir: Path | None = None,
) -> list[dict]:
    """Recorre las páginas de inicio de una web municipal y devuelve PDFs candidatos."""
    user_agent = obtener_user_agent(cfg)
    espera_s = float(cfg.get("espera_minima_s", 3.0))
    timeout_s = float(cfg.get("timeout_s", 20))
    reintentos = int(cfg.get("max_reintentos", 3))
    selectores = fuente.get("selectores", {})
    source_id = fuente["id"]
    municipio = fuente["municipio"]

    paginas_pendientes = [fuente["url_inicio"]] + list(fuente.get("urls_extra", []))
    paginas_vistas = set()
    fichas_vistas = set()
    documentos = {}

    while paginas_pendientes:
        pag_url = paginas_pendientes.pop(0).split("#", 1)[0]
        if pag_url in paginas_vistas:
            continue
        paginas_vistas.add(pag_url)

        permitido, _ = comprobar_robots(
            client, pag_url, user_agent, cache_robots, dominio_ts,
            espera_s, timeout_s, run_id, source_id, municipio, log_dir=log_dir,
        )
        if not permitido:
            continue

        resp, dur_ms, err = peticion_cortes(
            client, pag_url, dominio_ts, espera_s, timeout_s, reintentos, contadores=contadores,
        )
        if err or resp is None or resp.status_code >= 400:
            escribir_log(
                "ERROR", run_id, source_id, municipio, "fetch_error",
                log_dir=log_dir, url=pag_url, status=(resp.status_code if resp else 0),
                duration_ms=dur_ms, msg=err or f"HTTP {resp.status_code}",
            )
            continue

        # Paginación opcional (p. ej. Portugalete ?page=1..4).
        sel_pag = selectores.get("paginacion")
        if sel_pag:
            for _, pag_extra in extraer_enlaces_html(resp.text, str(resp.url), sel_pag):
                if pag_extra not in paginas_vistas and pag_extra not in paginas_pendientes:
                    paginas_pendientes.append(pag_extra)

        # Modo 2 niveles (listado → ficha → PDF, como Basauri) si hay enlace_ficha.
        sel_ficha = selectores.get("enlace_ficha")
        sel_pdf = selectores.get("enlace_pdf", "a[href*='.pdf']")
        enlaces_pdf = extraer_enlaces_html(resp.text, str(resp.url), sel_pdf)
        enlaces_ficha = extraer_enlaces_html(resp.text, str(resp.url), sel_ficha) if sel_ficha else []

        escribir_log(
            "INFO", run_id, source_id, municipio, "fetch_ok",
            log_dir=log_dir, url=pag_url, status=resp.status_code,
            bytes_descargados=len(resp.content), duration_ms=dur_ms,
            items=len(enlaces_ficha) + len(enlaces_pdf),
            msg="Listado procesado",
        )

        for titulo_pdf, url_pdf in enlaces_pdf:
            if ".pdf" in url_pdf.lower() and url_pdf not in documentos:
                documentos[url_pdf] = {"titulo": titulo_pdf, "url": url_pdf, "fecha_publicacion": ""}

        for titulo_ficha, url_ficha in enlaces_ficha:
            if url_ficha in fichas_vistas:
                continue
            fichas_vistas.add(url_ficha)

            perm_f, _ = comprobar_robots(
                client, url_ficha, user_agent, cache_robots, dominio_ts,
                espera_s, timeout_s, run_id, source_id, municipio, log_dir=log_dir,
            )
            if not perm_f:
                continue

            rf, dur_f, err_f = peticion_cortes(
                client, url_ficha, dominio_ts, espera_s, timeout_s, reintentos, contadores=contadores,
            )
            if err_f or rf is None or rf.status_code >= 400:
                escribir_log(
                    "ERROR", run_id, source_id, municipio, "fetch_error",
                    log_dir=log_dir, url=url_ficha, status=(rf.status_code if rf else 0),
                    duration_ms=dur_f, msg=err_f or f"HTTP {rf.status_code}",
                )
                continue

            pdfs_ficha = [
                (t, u) for t, u in extraer_enlaces_html(rf.text, str(rf.url), sel_pdf)
                if ".pdf" in u.lower()
            ]
            escribir_log(
                "INFO", run_id, source_id, municipio, "fetch_ok",
                log_dir=log_dir, url=url_ficha, status=rf.status_code,
                bytes_descargados=len(rf.content), duration_ms=dur_f,
                items=len(pdfs_ficha), msg="Ficha procesada",
            )
            for titulo_pdf, url_pdf in pdfs_ficha:
                if url_pdf not in documentos:
                    titulo_final = titulo_ficha if len(titulo_ficha) >= len(titulo_pdf) else titulo_pdf
                    documentos[url_pdf] = {"titulo": titulo_final, "url": url_pdf, "fecha_publicacion": ""}

    return list(documentos.values())


def listar_boletin_bopv(
    client: httpx.Client,
    fuente: dict,
    cfg: dict,
    palabras_globales: list[str],
    cache_robots: dict,
    dominio_ts: dict[str, float],
    run_id: str,
    contadores: dict[str, int],
    log_dir: Path | None = None,
) -> list[dict]:
    """Lee el RSS del último BOPV y filtra solo metadatos normativos sin datos personales."""
    source_id = fuente["id"]
    municipio = fuente["municipio"]
    url = fuente["url_inicio"]
    user_agent = obtener_user_agent(cfg)
    espera_s = float(cfg.get("espera_minima_s", 3.0))
    timeout_s = float(fuente.get("timeout_s", cfg.get("timeout_s", 20)))
    reintentos = int(cfg.get("max_reintentos", 3))

    permitido, _ = comprobar_robots(
        client, url, user_agent, cache_robots, dominio_ts,
        espera_s, timeout_s, run_id, source_id, municipio, log_dir=log_dir,
    )
    if not permitido:
        return []

    resp, dur_ms, err = peticion_cortes(
        client, url, dominio_ts, espera_s=espera_s, timeout_s=timeout_s,
        max_reintentos=reintentos, contadores=contadores,
    )
    if err or resp is None or resp.status_code >= 400:
        escribir_log(
            "ERROR", run_id, source_id, municipio, "fetch_error",
            log_dir=log_dir, url=url, status=(resp.status_code if resp else None),
            duration_ms=dur_ms, msg=err or "Error leyendo RSS BOPV",
        )
        return []

    escribir_log(
        "INFO", run_id, source_id, municipio, "fetch_ok",
        log_dir=log_dir, url=url, status=resp.status_code,
        bytes_descargados=len(resp.content), duration_ms=dur_ms,
        msg="RSS BOPV descargado",
    )

    root = ET.fromstring(resp.content)
    boletin_titulo = (root.findtext("./channel/title") or "").strip()
    excluidas = [normalizar_texto(p) for p in fuente.get("excluir_palabras", [])]
    documentos: list[dict] = []

    for item in root.findall("./channel/item"):
        titulo = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        if not titulo or not link:
            continue

        norm_titulo = normalizar_texto(titulo)
        if any(exc in norm_titulo for exc in excluidas):
            continue

        coincidencias = detectar_palabras_clave(
            titulo, palabras_globales, fuente.get("palabras_clave"),
        )
        if not coincidencias:
            continue

        doc_id = Path(unquote(urlparse(link).path)).stem or hashlib.sha256(link.encode()).hexdigest()[:10]
        resumen_meta = {
            "boletin": boletin_titulo,
            "titulo": titulo,
            "url": link,
            "fecha_publicacion": pub_date,
            "palabras_clave": coincidencias,
        }
        documentos.append({
            "titulo": titulo,
            "url": link,
            "fecha_publicacion": pub_date,
            "nombre_archivo": f"{doc_id}.json",
            "contenido_json": resumen_meta,
            "palabras_clave": coincidencias,
        })

    return documentos


def listar_geodatos(fuente: dict) -> list[dict]:
    """Devuelve la lista de recursos geográficos directos configurados para la fuente."""
    urls = [fuente["url_inicio"]] + list(fuente.get("urls_extra", []))
    crs = fuente.get("crs", "EPSG:25830")
    documentos: list[dict] = []
    for url in urls:
        parsed = urlparse(url)
        nombre = Path(unquote(parsed.path)).name or "recurso"
        if "GetCapabilities" in url:
            servicio = "wfs" if "WFS" in url.upper() else "wms"
            partes = [p for p in parsed.path.strip("/").split("/") if p]
            base_ogc = partes[-2] if len(partes) >= 2 else (partes[-1] if partes else "ogc")
            nombre = f"{base_ogc}_{servicio}_capabilities.xml"
        documentos.append({
            "titulo": f"{fuente['id']} ({crs}): {nombre}",
            "url": url,
            "fecha_publicacion": "",
            "nombre_archivo": nombre,
        })
    return documentos


def listar_geodatos_ckan(
    client: httpx.Client,
    fuente: dict,
    cfg: dict,
    cache_robots: dict,
    dominio_ts: dict[str, float],
    run_id: str,
    contadores: dict[str, int],
    log_dir: Path | None = None,
) -> list[dict]:
    """Consulta la API CKAN de OpenDataBizkaia y lista los recursos descargables."""
    source_id = fuente["id"]
    municipio = fuente["municipio"]
    api_base = fuente["url_inicio"]
    crs = fuente.get("crs", "EPSG:25830")
    user_agent = obtener_user_agent(cfg)
    espera_s = float(cfg.get("espera_minima_s", 3.0))
    timeout_s = float(fuente.get("timeout_s", cfg.get("timeout_s", 20)))
    reintentos = int(cfg.get("max_reintentos", 3))

    documentos: list[dict] = []
    for dataset_id in fuente.get("datasets", []):
        if contadores["peticiones"] >= contadores["max_peticiones"]:
            break
        url_api = f"{api_base}?id={dataset_id}"
        permitido, _ = comprobar_robots(
            client, url_api, user_agent, cache_robots, dominio_ts,
            espera_s, timeout_s, run_id, source_id, municipio, log_dir=log_dir,
        )
        if not permitido:
            continue

        resp, dur_ms, err = peticion_cortes(
            client, url_api, dominio_ts, espera_s=espera_s, timeout_s=timeout_s,
            max_reintentos=reintentos, contadores=contadores,
        )
        if err or resp is None or resp.status_code >= 400:
            escribir_log(
                "ERROR", run_id, source_id, municipio, "fetch_error",
                log_dir=log_dir, url=url_api, status=(resp.status_code if resp else None),
                duration_ms=dur_ms, msg=err or f"Error CKAN {dataset_id}",
            )
            continue

        recursos = resp.json().get("result", {}).get("resources", [])
        escribir_log(
            "INFO", run_id, source_id, municipio, "fetch_ok",
            log_dir=log_dir, url=url_api, status=resp.status_code,
            bytes_descargados=len(resp.content), duration_ms=dur_ms,
            items=len(recursos), msg=f"Dataset CKAN {dataset_id}",
        )
        for rec in recursos:
            rec_url = (rec.get("url") or "").strip()
            if not rec_url:
                continue
            nombre = (rec.get("name") or Path(unquote(urlparse(rec_url).path)).name or dataset_id).strip()
            fmt = (rec.get("format") or "").lower()
            if "." not in nombre:
                ext = ".csv" if "csv" in fmt else (".zip" if "zip" in fmt else "")
                nombre += ext
            documentos.append({
                "titulo": f"{dataset_id} ({crs}): {nombre}",
                "url": rec_url,
                "fecha_publicacion": (rec.get("last_modified") or "")[:10],
                "nombre_archivo": f"{dataset_id}__{nombre}",
            })
    return documentos


def _nombre_archivo_seguro(
    url: str, carpeta_destino: Path, nombre_preferido: str | None = None,
) -> Path:
    """Genera una ruta de destino segura y evita colisiones de nombre entre URLs."""
    nombre_raw = nombre_preferido or Path(unquote(urlparse(url).path)).name or "documento.pdf"
    nombre_limpio = re.sub(r"[^A-Za-z0-9._-]+", "_", nombre_raw).strip("_")
    if "." not in nombre_limpio:
        nombre_limpio += ".pdf"
    ruta = carpeta_destino / nombre_limpio
    if ruta.exists():
        sufijo = hashlib.sha256(url.encode("utf-8")).hexdigest()[:8]
        ruta = carpeta_destino / f"{ruta.stem}_{sufijo}{ruta.suffix}"
    return ruta


def construir_evento(
    run_id: str,
    source_id: str,
    municipio: str,
    tipo_evento: str,
    titulo: str,
    url: str,
    fecha_publicacion: str,
    sha256: str,
    ruta_local: str,
    palabras_clave: list[str],
) -> dict:
    """Construye el diccionario JSON de novedad con el esquema del proyecto."""
    return {
        "event_id": str(uuid.uuid4()),
        "run_id": run_id,
        "ts": ahora_iso(),
        "source_id": source_id,
        "municipio": municipio,
        "tipo_evento": tipo_evento,
        "titulo": titulo,
        "url": url,
        "fecha_publicacion": fecha_publicacion,
        "sha256": sha256,
        "ruta_local": ruta_local,
        "palabras_clave": palabras_clave,
    }


def procesar_documento(
    client: httpx.Client,
    conn: sqlite3.Connection,
    fuente: dict,
    doc: dict,
    cfg: dict,
    palabras_globales: list[str],
    cache_robots: dict,
    dominio_ts: dict[str, float],
    run_id: str,
    contadores: dict[str, int],
    dry_run: bool = False,
    base_raw: Path = RUTA_RAW,
    base_geo: Path = RUTA_GEO,
    log_dir: Path | None = None,
) -> dict | None:
    """Filtra por relevancia, verifica ETag/SHA-256, descarga si procede y devuelve evento."""
    source_id = fuente["id"]
    municipio = fuente["municipio"]
    tipo_fuente = fuente.get("tipo", "")
    es_geodato = tipo_fuente.startswith("geodatos")
    url = doc["url"]
    titulo = doc["titulo"]

    nombre_archivo = doc.get("nombre_archivo") or unquote(Path(urlparse(url).path).name)
    if es_geodato:
        coincidencias = doc.get("palabras_clave") or [fuente.get("crs", "EPSG:25830")]
    elif "palabras_clave" in doc:
        coincidencias = doc["palabras_clave"]
    else:
        coincidencias = detectar_palabras_clave(
            f"{titulo} {nombre_archivo}",
            palabras_globales,
            fuente.get("palabras_clave"),
            excluir_municipios=(tipo_fuente == "web_municipal"),
        )
        if not coincidencias:
            return None

    user_agent = obtener_user_agent(cfg)
    espera_s = float(cfg.get("espera_minima_s", 3.0))
    timeout_s = float(fuente.get("timeout_s", cfg.get("timeout_s", 20)))
    reintentos = int(cfg.get("max_reintentos", 3))

    if "contenido_json" not in doc:
        permitido, _ = comprobar_robots(
            client, url, user_agent, cache_robots, dominio_ts,
            espera_s, timeout_s, run_id, source_id, municipio, log_dir=log_dir,
        )
        if not permitido:
            return None

    previo = conn.execute(
        "SELECT etag, last_modified, sha256, ruta_local FROM documentos_vistos WHERE source_id = ? AND url = ?",
        (source_id, url),
    ).fetchone()

    if dry_run:
        evento_log = "geo_new_version" if es_geodato else ("doc_changed" if previo else "doc_new")
        escribir_log(
            "INFO", run_id, source_id, municipio, evento_log,
            log_dir=log_dir, url=url, msg=f"[dry-run] {titulo}",
        )
        return None

    if "contenido_json" in doc:
        contenido_bytes = json.dumps(doc["contenido_json"], ensure_ascii=False, indent=2).encode("utf-8")
        status_code, dur_ms, etag_resp, lm_resp = 200, 0, None, None
    else:
        resp, dur_ms, err = peticion_cortes(
            client,
            url,
            dominio_ts,
            espera_s=espera_s,
            timeout_s=timeout_s,
            max_reintentos=reintentos,
            etag=(previo["etag"] if previo else None),
            last_modified=(previo["last_modified"] if previo else None),
            contadores=contadores,
        )
        if err or resp is None:
            escribir_log(
                "ERROR", run_id, source_id, municipio, "fetch_error",
                log_dir=log_dir, url=url, duration_ms=dur_ms, msg=err or "Error descarga",
            )
            return None

        if resp.status_code == 304:
            escribir_log(
                "INFO", run_id, source_id, municipio, "not_modified",
                log_dir=log_dir, url=url, status=304, duration_ms=dur_ms, msg="Sin cambios (304)",
            )
            return None

        if resp.status_code >= 400:
            escribir_log(
                "ERROR", run_id, source_id, municipio, "fetch_error",
                log_dir=log_dir, url=url, status=resp.status_code, duration_ms=dur_ms,
                msg=f"HTTP {resp.status_code}",
            )
            return None

        contenido_bytes = resp.content
        status_code = resp.status_code
        etag_resp = resp.headers.get("ETag")
        lm_resp = resp.headers.get("Last-Modified")

    sha256 = hashlib.sha256(contenido_bytes).hexdigest()

    if previo and previo["sha256"] == sha256:
        conn.execute(
            "UPDATE documentos_vistos SET etag = ?, last_modified = ?, fecha_visto = ? WHERE source_id = ? AND url = ?",
            (etag_resp or previo["etag"], lm_resp or previo["last_modified"], ahora_iso(), source_id, url),
        )
        conn.commit()
        escribir_log(
            "INFO", run_id, source_id, municipio, "not_modified",
            log_dir=log_dir, url=url, status=status_code,
            bytes_descargados=len(contenido_bytes), duration_ms=dur_ms,
            msg="Sin cambios (sha256 idéntico)",
        )
        return None

    if es_geodato:
        carpeta_destino = base_geo / source_id
    else:
        fecha_hoy = datetime.now().strftime("%Y-%m-%d")
        carpeta_destino = base_raw / source_id / fecha_hoy
    carpeta_destino.mkdir(parents=True, exist_ok=True)
    ruta_archivo = _nombre_archivo_seguro(url, carpeta_destino, nombre_preferido=doc.get("nombre_archivo"))
    ruta_archivo.write_bytes(contenido_bytes)

    try:
        ruta_rel = str(ruta_archivo.relative_to(RAIZ_PROYECTO))
    except ValueError:
        ruta_rel = str(ruta_archivo)

    es_modificado = previo is not None
    conn.execute(
        """
        INSERT INTO documentos_vistos (source_id, url, etag, last_modified, sha256, ruta_local, titulo, fecha_visto)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(source_id, url) DO UPDATE SET
            etag = excluded.etag,
            last_modified = excluded.last_modified,
            sha256 = excluded.sha256,
            ruta_local = excluded.ruta_local,
            titulo = excluded.titulo,
            fecha_visto = excluded.fecha_visto
        """,
        (source_id, url, etag_resp, lm_resp, sha256, ruta_rel, titulo, ahora_iso()),
    )
    conn.commit()

    evento_log = "geo_new_version" if es_geodato else ("doc_changed" if es_modificado else "doc_new")
    escribir_log(
        "INFO", run_id, source_id, municipio, evento_log,
        log_dir=log_dir, url=url, status=status_code,
        bytes_descargados=len(contenido_bytes), duration_ms=dur_ms,
        msg=titulo,
    )
    escribir_log(
        "INFO", run_id, source_id, municipio, "doc_downloaded",
        log_dir=log_dir, url=url, bytes_descargados=len(contenido_bytes),
        msg=ruta_rel,
    )

    return construir_evento(
        run_id=run_id,
        source_id=source_id,
        municipio=municipio,
        tipo_evento="geodato_actualizado" if es_geodato else ("documento_modificado" if es_modificado else "documento_nuevo"),
        titulo=titulo,
        url=url,
        fecha_publicacion=doc.get("fecha_publicacion", ""),
        sha256=sha256,
        ruta_local=ruta_rel,
        palabras_clave=coincidencias,
    )


def ejecutar_fuente(
    fuente_id: str,
    ruta_yaml: Path = RUTA_FUENTES,
    ruta_db: Path = RUTA_DB,
    base_raw: Path = RUTA_RAW,
    log_dir: Path | None = None,
    dry_run: bool = False,
    client: httpx.Client | None = None,
) -> list[dict]:
    """Ejecuta el ciclo completo de adquisición para una fuente configurada."""
    cfg, palabras_globales, fuentes = cargar_fuentes(ruta_yaml)
    fuente = next((f for f in fuentes if f["id"] == fuente_id), None)
    if fuente is None:
        raise ValueError(f"Fuente no encontrada en YAML: {fuente_id}")

    run_id = str(uuid.uuid4())
    municipio = fuente.get("municipio", "desconocido")
    escribir_log(
        "INFO", run_id, fuente_id, municipio, "run_start",
        log_dir=log_dir, msg=f"Inicio ejecución (dry_run={dry_run})",
    )

    if not fuente.get("activa", False):
        escribir_log(
            "INFO", run_id, fuente_id, municipio, "run_end",
            log_dir=log_dir, items=0, msg=f"Fuente desactivada: {fuente.get('motivo', '')}",
        )
        return []

    conn = abrir_bd(ruta_db)
    cache_robots: dict = {}
    dominio_ts: dict[str, float] = {}
    contadores = {
        "peticiones": 0,
        "max_peticiones": int(fuente.get("max_peticiones", cfg.get("max_peticiones", 150))),
    }
    eventos: list[dict] = []

    cerrar_cliente = client is None
    if client is None:
        client = httpx.Client(headers={"User-Agent": obtener_user_agent(cfg)})

    try:
        tipo = fuente.get("tipo")
        if tipo in ("web_municipal", "boletin_cotpv"):
            candidatos = listar_documentos_web(
                client, fuente, cfg, cache_robots, dominio_ts, run_id, contadores, log_dir=log_dir,
            )
        elif tipo == "boletin_bopv":
            candidatos = listar_boletin_bopv(
                client, fuente, cfg, palabras_globales, cache_robots, dominio_ts, run_id, contadores, log_dir=log_dir,
            )
        elif tipo == "geodatos":
            candidatos = listar_geodatos(fuente)
        elif tipo == "geodatos_ckan":
            candidatos = listar_geodatos_ckan(
                client, fuente, cfg, cache_robots, dominio_ts, run_id, contadores, log_dir=log_dir,
            )
        else:
            escribir_log(
                "WARNING", run_id, fuente_id, municipio, "run_end",
                log_dir=log_dir, items=0, msg=f"Tipo de fuente aún no implementado en esta rama: {tipo}",
            )
            return []

        for doc in candidatos:
            if contadores["peticiones"] >= contadores["max_peticiones"]:
                break
            ev = procesar_documento(
                client, conn, fuente, doc, cfg, palabras_globales,
                cache_robots, dominio_ts, run_id, contadores,
                dry_run=dry_run, base_raw=base_raw, log_dir=log_dir,
            )
            if ev is not None:
                eventos.append(ev)

        escribir_log(
            "INFO", run_id, fuente_id, municipio, "run_end",
            log_dir=log_dir, items=len(eventos),
            msg=f"Fin ejecución: candidatos={len(candidatos)} novedades={len(eventos)} peticiones={contadores['peticiones']}",
        )
        return eventos
    finally:
        conn.close()
        if cerrar_cliente:
            client.close()


def ejecutar_todas(
    ruta_yaml: Path = RUTA_FUENTES,
    ruta_db: Path = RUTA_DB,
    base_raw: Path = RUTA_RAW,
    log_dir: Path | None = None,
    dry_run: bool = False,
) -> list[dict]:
    """Ejecuta todas las fuentes activas definidas en fuentes.yaml."""
    _, _, fuentes = cargar_fuentes(ruta_yaml)
    todos_eventos: list[dict] = []
    for f in fuentes:
        if f.get("activa", False):
            todos_eventos.extend(
                ejecutar_fuente(
                    f["id"], ruta_yaml=ruta_yaml, ruta_db=ruta_db,
                    base_raw=base_raw, log_dir=log_dir, dry_run=dry_run,
                )
            )
    return todos_eventos


def main() -> None:
    """Punto de entrada CLI simple para pruebas directas del scraper."""
    parser = argparse.ArgumentParser(description="Scraper normativo de RegulAI")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--fuente", help="ID de la fuente en fuentes.yaml")
    grupo.add_argument("--todas", action="store_true", help="Ejecutar todas las fuentes activas")
    parser.add_argument("--dry-run", action="store_true", help="Simular sin descargar ni modificar state.db")
    args = parser.parse_args()

    if args.todas:
        eventos = ejecutar_todas(dry_run=args.dry_run)
    else:
        eventos = ejecutar_fuente(args.fuente, dry_run=args.dry_run)
    print(f"Novedades detectadas: {len(eventos)}")


if __name__ == "__main__":
    main()
