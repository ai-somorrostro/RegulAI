"""Orquestación con Prefect del módulo de adquisición de RegulAI.
Coordina la captura de fuentes normativas/geodatos y la publicación de novedades en Kafka."""

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("DO_NOT_TRACK", "1")
os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")

from prefect import flow, task

CARPETA_SCRAPER = Path(__file__).resolve().parent
if str(CARPETA_SCRAPER) not in sys.path:
    sys.path.insert(0, str(CARPETA_SCRAPER))

from kafka_producer import publicar_eventos  # noqa: E402
from scraper import RUTA_FUENTES, cargar_fuentes, ejecutar_fuente  # noqa: E402


@task(name="adquirir-fuente", retries=2, retry_delay_seconds=5)
def tarea_adquirir_fuente(fuente_id: str, dry_run: bool = False) -> list[dict]:
    """Ejecuta el scraping cortés de una fuente y devuelve la lista de novedades."""
    return ejecutar_fuente(fuente_id, dry_run=dry_run)


@task(name="publicar-novedades", retries=2, retry_delay_seconds=5)
def tarea_publicar_novedades(eventos: list[dict], dry_run: bool = False) -> dict[str, int]:
    """Vacía la cola outbox pendiente y publica los eventos nuevos en Kafka."""
    return publicar_eventos(eventos, dry_run=dry_run)


@flow(name="regulai-scraper")
def flujo_scraping(
    fuente: str | None = None,
    todas: bool = False,
    dry_run: bool = False,
) -> dict[str, int]:
    """Flujo principal: adquiere fuentes activas y publica novedades en Kafka/outbox."""
    if not fuente and not todas:
        raise ValueError("Debes indicar --fuente <id> o --todas.")

    if fuente:
        ids_fuentes = [fuente]
    else:
        _, _, fuentes = cargar_fuentes(RUTA_FUENTES)
        ids_fuentes = [f["id"] for f in fuentes if f.get("activa", False)]

    todos_eventos: list[dict] = []
    for fid in ids_fuentes:
        eventos_fuente = tarea_adquirir_fuente(fid, dry_run=dry_run)
        todos_eventos.extend(eventos_fuente)

    resumen_kafka = tarea_publicar_novedades(todos_eventos, dry_run=dry_run)
    return {
        "fuentes_ejecutadas": len(ids_fuentes),
        "novedades": len(todos_eventos),
        **resumen_kafka,
    }


def main() -> None:
    """Punto de entrada CLI del flujo Prefect."""
    parser = argparse.ArgumentParser(description="Pipeline Prefect de scraping de RegulAI")
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument("--fuente", help="ID de la fuente en fuentes.yaml")
    grupo.add_argument("--todas", action="store_true", help="Ejecutar todas las fuentes activas")
    parser.add_argument("--dry-run", action="store_true", help="Simular sin descargar ni publicar en Kafka")
    args = parser.parse_args()

    resumen = flujo_scraping(fuente=args.fuente, todas=args.todas, dry_run=args.dry_run)
    print(
        f"Fuentes: {resumen['fuentes_ejecutadas']} | "
        f"Novedades: {resumen['novedades']} | "
        f"Publicados: {resumen['publicados']} | "
        f"Encolados outbox: {resumen['encolados']} | "
        f"Outbox reenviados: {resumen['outbox_enviados']} | "
        f"Outbox pendientes: {resumen['outbox_pendientes']}"
    )


if __name__ == "__main__":
    main()
