"""FastAPI application entrypoint for VetAssign AI."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.agents.runner import AssignmentOrchestrator
from app.api.routes import router
from app.config import get_settings
from app.services.llm_factory import LLMConfigurationError


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.ensure_directories()
    orchestrator = AssignmentOrchestrator(settings=settings)
    await orchestrator.init()
    app.state.settings = settings
    app.state.orchestrator = orchestrator
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Faculty of Veterinary Medicine Academic Assignment & Document Studio.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(LLMConfigurationError)
    async def llm_config_error_handler(_: Request, exc: LLMConfigurationError):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    app.include_router(router)
    return app


app = create_app()
