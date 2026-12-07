"""GigBid API. Serves the built web app too, so one public URL is enough."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from agent import llm
from agent.settings import ROOT, config
from apps.api import service
from apps.api.auth.security import seed_reviewer
from apps.api.routers import auth, insights, jobs
from apps.api.schemas.models import Health


@asynccontextmanager
async def lifespan(_: FastAPI):
    seed_reviewer()
    yield


app = FastAPI(title="GigBid API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_methods=["*"], allow_headers=["*"],
                   allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","))
for module in (auth, jobs, insights):
    app.include_router(module.router)


@app.get("/api/health", response_model=Health)
def health():
    cfg = config()
    return Health(ok=True, marketplace=service.health["marketplace"],
                  model_profile=cfg["models"]["profile"], llm=llm.available("writer"),
                  rag_variant=cfg["retrieval"]["variant"])


DIST = ROOT / "apps" / "web" / "dist"


@app.get("/{path:path}", include_in_schema=False)
def web(path: str):
    file = (DIST / path).resolve()
    if path and file.is_file() and file.is_relative_to(DIST.resolve()):
        return FileResponse(file)
    if (DIST / "index.html").exists():
        return FileResponse(DIST / "index.html")
    return {"detail": "web app not built; run: npm --prefix apps/web run build"}
