"""Preparación administrativa explícita. La API nunca usa credenciales de administrador."""
import json
import os
from dotenv import dotenv_values, set_key
from elasticsearch import Elasticsearch
from app.config import ROOT, get_settings


def main():
    s = get_settings()
    env_path = ROOT / '.env.cluster'
    env = {**dotenv_values(env_path), **os.environ}
    with Elasticsearch([h.strip() for h in s.es_hosts.split(',')], ca_certs=s.es_ca,
                       basic_auth=(env.get('ES_ELASTIC_USER', 'elastic'), env['ES_ELASTIC_PASSWORD']),
                       request_timeout=s.request_timeout) as admin:
        ilm_policy = json.loads((ROOT / 'infra/elasticsearch/ilm/regulai-chat-history-ilm.json').read_text())
        admin.ilm.put_lifecycle(name='regulai-chat-history-ilm', body=ilm_policy)
        template = json.loads((ROOT / 'infra/elasticsearch/chat-history-template.json').read_text())
        admin.indices.put_index_template(name='regulai-chat-history-v1', body=template)
        if not admin.indices.exists_alias(name='chat-history-write'):
            admin.indices.create(
                index='chat-history-000001',
                aliases={'chat-history-write': {'is_write_index': True}},
            )
        current = env.get('ES_API_KEY_HISTORY')
        if current and current != '<REEMPLAZAR>':
            print('Plantilla instalada. Clave de historial existente conservada.')
            return
        key = admin.security.create_api_key(name='regulai-chat-history', expiration='90d', role_descriptors={
            'history_writer': {'cluster': [], 'indices': [{'names': ['chat-history-*'],
                                'privileges': ['auto_configure', 'create_doc']}]}})
        try:
            env_path.chmod(0o600)
            set_key(str(env_path), 'ES_API_KEY_HISTORY', key['encoded'])
        except Exception:
            admin.security.invalidate_api_key(ids=[key['id']])
            raise
        print('Plantilla instalada y clave limitada guardada en configuración local (caduca en 90 días).')


if __name__ == '__main__':
    main()
