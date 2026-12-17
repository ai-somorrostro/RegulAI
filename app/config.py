"""Configuración y clientes compartidos; importar no abre conexiones."""
from functools import lru_cache
from pathlib import Path
from threading import Lock

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env.cluster', extra='ignore')
    es_hosts: str
    es_api_key_app: SecretStr
    es_api_key_history: SecretStr | None = None
    llm_timeout: int = Field(default=120, ge=1, le=300)
    es_ca: str = '/etc/regulai/ca.crt'
    es_index: str = 'regulai-articulos-v2'
    pg_host: str
    pg_port: int = 5432
    pg_user: str = 'regulai'
    pg_password: SecretStr
    pg_db: str = 'regulai'
    vllm_base_url: str = 'http://localhost:8000/v1'
    vllm_model: str = 'Qwen/Qwen3.5-35B-A3B-GPTQ-Int4'
    vllm_api_key: SecretStr = SecretStr('local')
    vlm_base_url: str = 'http://localhost:8001/v1'
    vlm_model: str = 'Qwen/Qwen2.5-VL-7B-Instruct-AWQ'
    vlm_api_key: SecretStr = SecretStr('local')
    vlm_timeout: int = Field(default=120, ge=1, le=300)
    uploads_dir: Path = ROOT / 'data' / 'uploads'
    embedding_model: str = 'intfloat/multilingual-e5-large-instruct'
    embedding_device: str = 'cpu'
    search_size: int = Field(default=6, ge=1, le=20)
    search_candidates: int = Field(default=50, ge=20, le=200)
    request_timeout: int = Field(default=30, ge=1, le=120)


@lru_cache
def get_settings():
    return Settings()


@lru_cache
def get_es():
    from elasticsearch import Elasticsearch
    s = get_settings()
    return Elasticsearch([h.strip() for h in s.es_hosts.split(',') if h.strip()],
                         api_key=s.es_api_key_app.get_secret_value(), ca_certs=s.es_ca,
                         request_timeout=s.request_timeout)


def get_pg():
    import psycopg
    from psycopg.rows import dict_row
    s = get_settings()
    return psycopg.connect(host=s.pg_host, port=s.pg_port, dbname=s.pg_db,
                          user=s.pg_user, password=s.pg_password.get_secret_value(),
                          connect_timeout=s.request_timeout, row_factory=dict_row,
                          options=f'-c statement_timeout={s.request_timeout * 1000} -c default_transaction_read_only=on')


@lru_cache
def get_llm():
    from openai import OpenAI
    s = get_settings()
    return OpenAI(base_url=s.vllm_base_url, api_key=s.vllm_api_key.get_secret_value(),
                  timeout=s.llm_timeout, max_retries=0)


@lru_cache
def get_vlm():
    from openai import OpenAI
    s = get_settings()
    return OpenAI(base_url=s.vlm_base_url, api_key=s.vlm_api_key.get_secret_value(),
                  timeout=s.vlm_timeout, max_retries=0)


@lru_cache
def get_embedder():
    import torch
    from sentence_transformers import SentenceTransformer
    s = get_settings()
    dtype = torch.float32 if s.embedding_device == 'cpu' else torch.float16
    return SentenceTransformer(s.embedding_model, device=s.embedding_device,
                               model_kwargs={'dtype': dtype})


_embedding_lock = Lock()


def embed_query(question):
    # Misma instrucción, dimensión y normalización que en la ingesta.
    with _embedding_lock:
        return get_embedder().encode(
            'Instruct: Dada una consulta normativa, recupera el artículo legal relevante\nQuery: ' + question,
            normalize_embeddings=True,
        ).tolist()


@lru_cache
def get_history_es():
    from elasticsearch import Elasticsearch
    s = get_settings()
    if not s.es_api_key_history:
        raise RuntimeError('ES_API_KEY_HISTORY no configurada')
    return Elasticsearch([h.strip() for h in s.es_hosts.split(',') if h.strip()],
                         api_key=s.es_api_key_history.get_secret_value(), ca_certs=s.es_ca,
                         request_timeout=s.request_timeout, max_retries=0)
