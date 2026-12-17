"""Consumidor Kafka -> Polars -> PostgreSQL para novedades de RegulAI."""

from datetime import datetime, timezone
import json
import logging
import os
import time

from kafka import KafkaConsumer
import polars as pl
import psycopg

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("kafka_consumer")

DDL_TABLA = """
CREATE TABLE IF NOT EXISTS novedades_scraping (
    event_id TEXT PRIMARY KEY,
    run_id TEXT,
    source_id TEXT NOT NULL,
    municipio TEXT NOT NULL,
    titulo TEXT,
    url TEXT,
    fecha_evento TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    payload JSONB NOT NULL,
    procesado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_novedades_municipio ON novedades_scraping (municipio);
CREATE INDEX IF NOT EXISTS idx_novedades_fecha ON novedades_scraping (fecha_evento);
"""

SQL_INSERT = """
INSERT INTO novedades_scraping (event_id, run_id, source_id, municipio, titulo, url, fecha_evento, payload)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb)
ON CONFLICT (event_id) DO NOTHING;
"""


def conectar_postgres():
    """Abre conexión a PostgreSQL usando variables de entorno."""
    return psycopg.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5432")),
        dbname=os.getenv("PG_DB", "regulai"),
        user=os.getenv("PG_USER", "regulai"),
        password=os.getenv("PG_PASSWORD", ""),
    )


def asegurar_tabla(conn) -> None:
    """Crea la tabla novedades_scraping y sus índices si no existen."""
    with conn.cursor() as cur:
        cur.execute(DDL_TABLA)
    conn.commit()


def procesar_evento(evento: dict) -> dict | None:
    """Limpia y normaliza un evento con Polars; devuelve None si faltan campos clave."""
    if not isinstance(evento, dict):
        return None
    df = pl.DataFrame([{
        "event_id": str(evento.get("event_id") or "").strip(),
        "run_id": str(evento.get("run_id") or "").strip() or None,
        "source_id": str(evento.get("source_id") or "").strip().lower(),
        "municipio": str(evento.get("municipio") or "").strip().lower(),
        "titulo": str(evento.get("titulo") or "").strip() or None,
        "url": str(evento.get("url") or "").strip() or None,
        "fecha_raw": str(evento.get("timestamp") or evento.get("fecha") or "").strip(),
    }])

    fila = df.to_dicts()[0]
    if not fila["event_id"] or not fila["source_id"] or not fila["municipio"]:
        return None
    try:
        fila["fecha_evento"] = datetime.fromisoformat(fila.pop("fecha_raw").replace("Z", "+00:00"))
    except ValueError:
        fila["fecha_evento"] = datetime.now(timezone.utc)
    fila["payload"] = json.dumps(evento, ensure_ascii=False)
    return fila


def guardar_evento(conn, fila: dict) -> None:
    """Inserta el evento procesado en PostgreSQL de forma idempotente; hace rollback si falla."""
    try:
        with conn.cursor() as cur:
            cur.execute(
                SQL_INSERT,
                (
                    fila["event_id"], fila["run_id"], fila["source_id"],
                    fila["municipio"], fila["titulo"], fila["url"],
                    fila["fecha_evento"], fila["payload"],
                ),
            )
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise


def _reconectar_postgres(conn):
    """Cierra la conexión actual (si sigue abierta) y abre una nueva."""
    try:
        conn.close()
    except Exception:
        pass
    return conectar_postgres()


def procesar_mensaje(consumer, conn, msg, max_reintentos: int = 5, backoff_base: float = 2.0):
    """Procesa un mensaje Kafka y solo confirma el offset tras confirmar el INSERT en PostgreSQL.

    Si PostgreSQL falla, hace rollback y reintenta con backoff exponencial antes de avanzar,
    evitando que un commit posterior salte mensajes perdidos.
    """
    try:
        evento = json.loads(msg.value)
    except json.JSONDecodeError:
        logger.warning("Mensaje malformado en offset %s; se omite.", msg.offset)
        consumer.commit()
        return conn, False

    fila = procesar_evento(evento)
    if not fila:
        logger.warning("Evento incompleto en offset %s; se omite.", msg.offset)
        consumer.commit()
        return conn, False

    for intento in range(1, max_reintentos + 1):
        try:
            guardar_evento(conn, fila)
            consumer.commit()
            logger.info("Guardado event_id=%s (%s/%s)", fila["event_id"], fila["municipio"], fila["source_id"])
            return conn, True
        except Exception as exc:
            espera = min(backoff_base ** intento, 30.0)
            logger.error(
                "Error guardando event_id=%s en PostgreSQL (intento %d/%d, sin commit de offset): %s",
                fila["event_id"], intento, max_reintentos, exc,
            )
            if intento == max_reintentos:
                raise RuntimeError(
                    f"No se pudo persistir event_id={fila['event_id']} tras {max_reintentos} intentos; offset {msg.offset} sin confirmar."
                ) from exc
            time.sleep(espera)
            try:
                conn = _reconectar_postgres(conn)
            except Exception as rec_exc:
                logger.warning("Reconexión a PostgreSQL fallida en intento %d: %s", intento, rec_exc)
    return conn, False


def consumir() -> None:
    """Bucle principal: lee de Kafka, procesa con Polars, guarda en PostgreSQL y confirma offset."""
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092").strip()
    topic = os.getenv("KAFKA_TOPIC", "regulai.novedades").strip()
    group_id = os.getenv("KAFKA_GROUP_ID", "regulai-postgres-consumer").strip()

    conn = conectar_postgres()
    asegurar_tabla(conn)

    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=[s.strip() for s in bootstrap.split(",") if s.strip()],
        group_id=group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        value_deserializer=lambda b: b.decode("utf-8", errors="replace"),
    )
    logger.info("Escuchando topic '%s' en %s (grupo: %s)...", topic, bootstrap, group_id)

    try:
        for msg in consumer:
            conn, _ = procesar_mensaje(consumer, conn, msg)
    finally:
        consumer.close()
        conn.close()


if __name__ == "__main__":
    consumir()
