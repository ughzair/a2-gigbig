# Web app plus API in one image: used for the public deployment and by compose's "web" service.
FROM node:22-slim AS web
WORKDIR /web
COPY apps/web/package*.json ./
RUN npm ci
COPY apps/web ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app MODEL_CACHE=/app/.cache/models HOST=0.0.0.0 PORT=7860
COPY . .
COPY --from=web /web/dist apps/web/dist
RUN pip install --no-cache-dir . \
 && python -c "from rag.embed import embed, rerank; embed(['x']); rerank('a', ['b'])" \
 && mkdir -p logs && chmod -R 777 logs .cache
EXPOSE 7860
CMD ["python", "scripts/run_local.py"]
