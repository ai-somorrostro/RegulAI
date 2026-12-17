"""Servidor de inferencia multimodal (VLM): python -m scripts.serve_vlm."""
import os
import sys

from app.config import get_settings


def main():
    s = get_settings()
    args = [sys.executable, '-m', 'vllm.entrypoints.openai.api_server',
            '--model', s.vlm_model, '--host', '127.0.0.1', '--port', '8001',
            '--dtype', 'float16', '--max-model-len', '4096',
            '--gpu-memory-utilization', '0.25',
            '--limit-mm-per-prompt', '{"image": 1}', '--enforce-eager']
    os.execv(sys.executable, args)


if __name__ == '__main__':
    main()
