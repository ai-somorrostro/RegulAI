"""Productor Kafka con cola outbox en SQLite para eventos de novedades de RegulAI.
Garantiza que ningún evento se pierda si el broker Kafka no está disponible."""

import json
import os
import sqlite3
from pathlib import Path

from scraper import RUTA_DB, abrir_bd, ahora_iso, escribir_log

KAFKA_BOOTSTRAP_DEFECTO = "localhost:9092"
KAFKA_TOPIC_DEFECTO = "regulai.novedades"


def _config_kafka() -> tuple[str, str]:
    """Obtiene bootstrap servers y topic desde variables de entorno."""
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", KAFKA_BOOTSTRAP_DEFECTO).strip() or KAFKA_BOOTSTRAP_DEFECTO
    topic = os.getenv("KAFKA_TOPIC", KAFKA_TOPIC_DEFECTO).strip() or KAFKA_TOPIC_DEFECTO
    return bootstrap, topic


def crear_productor_kafka(bootstrap: str):
    """Crea un KafkaProducer JSON con timeout corto para detectar caída rápidamente."""
    from kafka import KafkaProducer

    return KafkaProducer(
        bootstrap_servers=[s.strip() for s in bootstrap.split(",") if s.strip()],
        value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode("utf-8"),
        acks="all",
        retries=1,
        request_timeout_ms=5000,
        max_block_ms=5000,
    )


def encolar_outbox(conn: sqlite3.Connection, evento: dict) -> None:
    """Guarda un evento pendiente en la tabla SQLite outbox sin duplicar event_id."""
    conn.execute(
        """
        INSERT OR IGNORE INTO outbox (event_id, run_id, payload_json, estado, intentos, created_at)
        VALUES (?, ?, ?, 'pendiente', 0, ?)
        """,
        (
            evento["event_id"],
            evento.get("run_id", "-"),
            json.dumps(evento, ensure_ascii=False),
            ahora_iso(),
        ),
    )
    conn.commit()


def _registrar_evento_log(evento: dict, tipo_log: str, msg: str, log_dir: Path | None = None) -> None:
    """Escribe una línea de log GROK asociada al evento publicado o encolado."""
    escribir_log(
        "INFO" if tipo_log == "event_published" else "WARNING",
        evento.get("run_id", "-"),
        evento.get("source_id", "-"),
        evento.get("municipio", "-"),
        tipo_log,
        log_dir=log_dir,
        url=evento.get("url"),
        items=1,
        msg=msg,
    )


def vaciar_outbox(
    conn: sqlite3.Connection,
    producer=None,
    topic: str | None = None,
    log_dir: Path | None = None,
) -> tuple[int, int]:
    """Reintenta publicar los eventos pendientes del outbox. Devuelve (enviados, pendientes)."""
    bootstrap, topic_cfg = _config_kafka()
    topic_final = topic or topic_cfg
    filas = conn.execute(
        "SELECT event_id, payload_json FROM outbox WHERE estado = 'pendiente' ORDER BY created_at ASC"
    ).fetchall()
    if not filas:
        return 0, 0

    cerrar_prod = False
    if producer is None:
        try:
            producer = crear_productor_kafka(bootstrap)
            cerrar_prod = True
        except Exception:
            return 0, len(filas)

    enviados = 0
    try:
        for fila in filas:
            evento = json.loads(fila["payload_json"])
            try:
                fut = producer.send(topic_final, value=evento)
                fut.get(timeout=5)
                conn.execute(
                    "UPDATE outbox SET estado = 'enviado', intentos = intentos + 1, sent_at = ? WHERE event_id = ?",
                    (ahora_iso(), fila["event_id"]),
                )
                conn.commit()
                enviados += 1
                _registrar_evento_log(evento, "event_published", f"Outbox reenviado a {topic_final}", log_dir)
            except Exception:
                conn.execute(
                    "UPDATE outbox SET intentos = intentos + 1 WHERE event_id = ?",
                    (fila["event_id"],),
                )
                conn.commit()
                break
        if enviados:
            producer.flush(timeout=5)
    finally:
        if cerrar_prod and producer is not None:
            producer.close()

    restantes = conn.execute("SELECT COUNT(*) FROM outbox WHERE estado = 'pendiente'").fetchone()[0]
    return enviados, int(restantes)


def publicar_eventos(
    eventos: list[dict],
    ruta_db: Path = RUTA_DB,
    dry_run: bool = False,
    log_dir: Path | None = None,
    producer=None,
) -> dict[str, int]:
    """Vacía el outbox pendiente y publica nuevos eventos en Kafka (o los encola si falla)."""
    if dry_run:
        return {"publicados": 0, "encolados": 0, "outbox_enviados": 0, "outbox_pendientes": 0}

    bootstrap, topic = _config_kafka()
    conn = abrir_bd(ruta_db)
    cerrar_prod = False
    prod = producer
    if prod is None:
        try:
            prod = crear_productor_kafka(bootstrap)
            cerrar_prod = True
        except Exception as exc:
            prod = None
            error_conexion = str(exc)
    else:
        error_conexion = ""

    try:
        outbox_enviados, outbox_pendientes = vaciar_outbox(conn, producer=prod, topic=topic, log_dir=log_dir)
        publicados = 0
        encolados = 0

        for ev in eventos:
            if prod is None:
                encolar_outbox(conn, ev)
                encolados += 1
                _registrar_evento_log(ev, "outbox_queued", f"Kafka no disponible: {error_conexion}", log_dir)
                continue
            try:
                fut = prod.send(topic, value=ev)
                fut.get(timeout=5)
                publicados += 1
                _registrar_evento_log(ev, "event_published", f"Publicado en {topic}", log_dir)
            except Exception as exc:
                encolar_outbox(conn, ev)
                encolados += 1
                _registrar_evento_log(ev, "outbox_queued", f"Error publicando en Kafka: {exc}", log_dir)

        if prod is not None and publicados:
            prod.flush(timeout=5)

        outbox_pendientes = int(
            conn.execute("SELECT COUNT(*) FROM outbox WHERE estado = 'pendiente'").fetchone()[0]
        )
        return {
            "publicados": publicados,
            "encolados": encolados,
            "outbox_enviados": outbox_enviados,
            "outbox_pendientes": outbox_pendientes,
        }
    finally:
        conn.close()
        if cerrar_prod and prod is not None:
            prod.close()
