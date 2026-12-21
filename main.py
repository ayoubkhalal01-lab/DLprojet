"""Root FastAPI entrypoint for Enzonic Deploy."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.main import app as backend_app


@asynccontextmanager
async def lifespan(_app: FastAPI):
    async with backend_app.router.lifespan_context(backend_app):
        yield


app = FastAPI(
    title=backend_app.title,
    version=backend_app.version,
    description=backend_app.description,
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
app.mount("/", backend_app)
