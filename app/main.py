"""FastAPI application factory. Run with:  uvicorn app.main:app --reload"""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from app.config import ROOT, settings
from app.routers import admin, auth, catalogue, me
from ml.artifacts import ModelsNotTrained

FRONTEND = ROOT / "frontend"
PAGES = {"", "shop", "product", "for-you", "account", "login", "register", "admin"}


def create_app() -> FastAPI:
    app = FastAPI(title="StyleSense API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json")

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie="stylesense_session",
        max_age=7 * 24 * 3600,
        same_site="lax",
        https_only=settings.is_production,
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if not request.url.path.startswith("/api/docs"):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' https: data:; style-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'",
            )
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", [])[1:]) or "request"
        message = str(first.get("msg", "Invalid input")).removeprefix("Value error, ")
        return JSONResponse(status_code=422, content={"detail": f"{field}: {message}", "errors": jsonable(exc.errors())})

    @app.exception_handler(ModelsNotTrained)
    async def not_trained(_request: Request, exc: ModelsNotTrained):
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code == 404 and not request.url.path.startswith("/api/"):
            return FileResponse(FRONTEND / "404.html", status_code=404)
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    for r in (auth.router, catalogue.router, me.router, admin.router):
        app.include_router(r)

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    app.mount("/static", StaticFiles(directory=FRONTEND / "static"), name="static")

    @app.get("/{page:path}", include_in_schema=False)
    def pages(page: str):
        name = page.strip("/")
        if name in PAGES:
            return FileResponse(FRONTEND / f"{name or 'index'}.html")
        raise StarletteHTTPException(404)

    return app


def jsonable(errors):
    return [{"loc": e.get("loc"), "msg": str(e.get("msg"))} for e in errors]


app = create_app()
