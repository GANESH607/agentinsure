"""FastAPI application entry point for the mock CRM."""

from fastapi import FastAPI

from agentinsure_core.errors import register_exception_handlers
from agentinsure_core.logging import configure_logging
from crm_mock.routes import router

configure_logging()

app = FastAPI(title="AgentInsure Mock CRM", version="0.1.0")
register_exception_handlers(app)
app.include_router(router, prefix="/api/v1")
