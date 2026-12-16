"""FastAPI application entry point for the public API."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from agentinsure_core.errors import register_exception_handlers
from agentinsure_core.logging import configure_logging
from api.routes import router
from api.documents import router as documents_router
from api.retrieval import router as retrieval_router
from api.questions import router as questions_router
from api.orchestrator import router as orchestrator_router
from api.auth import router as auth_router

configure_logging()

app = FastAPI(title="AgentInsure API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_exception_handlers(app)
app.include_router(router, prefix="/api/v1")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(retrieval_router, prefix="/api/v1")
app.include_router(questions_router, prefix="/api/v1")
app.include_router(orchestrator_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
