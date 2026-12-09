# RegulAI

Asistente RAG agéntico sobre normativa municipal (Elasticsearch, PostgreSQL y vLLM).

## Despliegue con Docker Compose

1. Copiar la plantilla de variables de entorno y rellenar las credenciales:
   ```bash
   cp .env.cluster.example .env.cluster
   ```
2. Levantar la API y el chatbot web:
   ```bash
   docker compose up -d --build
   ```
   La aplicación quedará disponible en `http://localhost:8088` (y la documentación OpenAPI en `/docs`).
3. *(Opcional)* Ejecutar el scraper bajo demanda:
   ```bash
   docker compose --profile ingesta run --rm scraper
   ```
4. Parar los contenedores:
   ```bash
   docker compose down
   ```
