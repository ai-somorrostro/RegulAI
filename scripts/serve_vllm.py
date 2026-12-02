"""Servidor de inferencia del bloque 1: python -m scripts.serve_vllm."""
import os
import sys

from app.config import get_settings


def main():
    s = get_settings()
    args = [sys.executable, '-m', 'vllm.entrypoints.openai.api_server',
            '--model', s.vllm_model, '--host', '127.0.0.1', '--port', '8000',
            '--dtype', 'float16', '--quantization', 'gptq_marlin',
            '--max-model-len', '8192', '--gpu-memory-utilization', '0.88',
            '--enforce-eager', '--enable-auto-tool-choice',
            '--tool-call-parser', 'qwen3_coder', '--reasoning-parser', 'qwen3']
    os.execv(sys.executable, args)


if __name__ == '__main__':
    main()
