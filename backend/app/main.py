"""
FastAPI application entrypoint.
Run locally with: uvicorn app.main:app --reload --app-dir backend
"""
from fastapi import FastAPI
from app.db.connection import init_db
from app.api import metadata, graph

app = FastAPI(
    title="Knowledge Graph Lineage Framework",
    description="Lineage, impact analysis, and root cause identification "
                 "for enterprise integration systems.",
    version="0.1.0",
)

app.include_router(metadata.router)
app.include_router(graph.router)


@app.on_event("startup")
def on_startup():
    init_db()


@app.get("/health")
def health():
    return {"status": "ok"}
