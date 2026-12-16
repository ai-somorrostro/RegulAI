"""Envía métricas de GPU (NVML) cada 5 s a Elasticsearch (logs-gpu-*) para Kibana."""
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import time

from elasticsearch import Elasticsearch
import pynvml

ROOT = Path(__file__).resolve().parents[1]


def _load_env() -> dict[str, str]:
    env = dict(os.environ)
    env_file = ROOT / '.env.cluster'
    if env_file.exists():
        for line in env_file.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#') and '=' in line:
                k, v = line.split('=', 1)
                env.setdefault(k.strip(), v.strip())
    return env


def _es_client(env: dict[str, str]) -> Elasticsearch:
    hosts = [h.strip() for h in env['ES_HOSTS'].split(',') if h.strip()]
    ca = env.get('ES_CA', '/etc/regulai/ca.crt')
    api_key = env.get('ES_API_KEY_LOGSTASH') or env.get('ES_API_KEY_METRICBEAT')
    if api_key and api_key != '<REEMPLAZAR>':
        return Elasticsearch(hosts, api_key=api_key, ca_certs=ca, request_timeout=5)
    return Elasticsearch(
        hosts,
        basic_auth=(env.get('ES_ELASTIC_USER', 'elastic'), env['ES_ELASTIC_PASSWORD']),
        ca_certs=ca,
        request_timeout=5,
    )


def _read_gpu() -> list[dict]:
    host = socket.gethostname()
    now = datetime.now(timezone.utc)
    docs = []
    for idx in range(pynvml.nvmlDeviceGetCount()):
        h = pynvml.nvmlDeviceGetHandleByIndex(idx)
        raw_name = pynvml.nvmlDeviceGetName(h)
        gpu_name = raw_name.decode('utf-8', errors='replace') if isinstance(raw_name, bytes) else str(raw_name)
        util = int(pynvml.nvmlDeviceGetUtilizationRates(h).gpu)
        mem = pynvml.nvmlDeviceGetMemoryInfo(h)
        used_mib, total_mib = round(mem.used / 1048576, 1), round(mem.total / 1048576, 1)
        mem_pct = round((mem.used / mem.total) * 100, 1) if mem.total else 0.0
        temp = int(pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU))
        power_w = round(pynvml.nvmlDeviceGetPowerUsage(h) / 1000, 1)
        limit_w = round(pynvml.nvmlDeviceGetEnforcedPowerLimit(h) / 1000, 1)

        procs = {}
        for fn in (pynvml.nvmlDeviceGetComputeRunningProcesses, pynvml.nvmlDeviceGetGraphicsRunningProcesses):
            for p in fn(h):
                vram = round(p.usedGpuMemory / 1048576, 1) if isinstance(p.usedGpuMemory, int) and 0 <= p.usedGpuMemory < (1 << 62) else None
                if p.pid not in procs or (vram is not None and (procs[p.pid] is None or vram > procs[p.pid])):
                    procs[p.pid] = vram
        ordered = sorted(procs.items(), key=lambda x: x[1] or 0, reverse=True)
        summary = []
        top_name, top_vram = None, None
        for pid, vram in ordered:
            try:
                pname = Path(f'/proc/{pid}/comm').read_text(encoding='utf-8', errors='replace').strip()
            except OSError:
                pname = f'pid-{pid}'
            if top_name is None:
                top_name, top_vram = pname, vram
            summary.append(f'{pname} (PID {pid}: {vram} MiB)' if vram is not None else f'{pname} (PID {pid})')

        estado = 'critical' if (mem_pct >= 97 or temp >= 85) else ('warning' if (mem_pct >= 92 or temp >= 78 or util >= 95) else 'ok')
        docs.append({
            '@timestamp': now.isoformat(), 'host_name': host, 'gpu_index': idx, 'gpu_name': gpu_name,
            'estado': estado, 'gpu_util_pct': util, 'mem_used_mib': used_mib, 'mem_total_mib': total_mib,
            'mem_used_pct': mem_pct, 'temperature_c': temp, 'power_draw_w': power_w, 'power_limit_w': limit_w,
            'process_count': len(ordered), 'top_process_name': top_name, 'top_process_vram_mib': top_vram,
            'processes_summary': ' | '.join(summary) if summary else 'Sin procesos',
        })
    return docs


def main() -> None:
    env = _load_env()
    interval = max(1.0, float(env.get('GPU_INTERVAL_SEC', '5')))
    es = _es_client(env)
    pynvml.nvmlInit()
    try:
        while True:
            try:
                index = 'logs-gpu-' + datetime.now(timezone.utc).strftime('%Y.%m.%d')
                for doc in _read_gpu():
                    es.index(index=index, document=doc)
            except Exception as exc:
                print(f'Error enviando métricas GPU: {exc}', flush=True)
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        pynvml.nvmlShutdown()


if __name__ == '__main__':
    main()
