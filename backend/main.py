"""HTTP boundary for the dashboard and legacy local demo."""
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from backend.config import ROOT, Settings
import os
import database
import guests
from functools import partial
from fastapi import Response, Depends
from llm import MODEL

class Session(BaseModel):
    model_config = ConfigDict(extra="forbid",str_strip_whitespace=True,strict=True)
    order: str | None = Field(default=None, pattern=r"^[0-9]{4}$")
    language: Literal["auto","en","hi","hinglish"] = "auto"
    lastLanguage: Literal["en","hi","hinglish"] = "en"
    locale: Literal["hi-IN","en-IN"] = "en-IN"
    fast: bool = True

class Message(Session):
    message: str = Field(min_length=1,max_length=300)
    token: str | None = Field(default=None,max_length=80)
    detail: str = Field(default="",max_length=200)

def create_app(settings=None, handler=None):
    cfg = settings or Settings.load()
    if handler is None:
        from server import answer
        handler = answer

    if cfg.groq:
        import voice  # Register plugins before TestClient or the ASGI lifespan starts.

    @asynccontextmanager
    async def lifespan(app):
        database.configure(cfg.database_url)
        guests.initialize()
        try:
            yield
        finally:
            database.shutdown()
            if cfg.groq:
                await voice.shutdown()

    app = FastAPI(title="VoxDesk API",version="1.0.0",lifespan=lifespan)

    hosts={"127.0.0.1:8766","localhost:8766","127.0.0.1:8765","localhost:8765"}
    if os.getenv("VOXDESK_CONTAINER")=="1":
        hosts.add("backend:8766")

    @app.middleware("http")
    async def protect(request: Request, call_next):
        if request.method=="POST":
            host=request.headers.get("host","")
            origin=request.headers.get("origin")
            if host not in hosts or (
                (origin or request.url.path=="/call") and origin!="http://"+host):
                return JSONResponse({"detail":"Invalid request origin"},status_code=403)
            size=request.headers.get("content-length","")
            if not size.isdigit() or not 0<int(size)<=4096:
                return JSONResponse({"detail":"Expected up to 4096 bytes"},status_code=413)
            if request.headers.get("content-type","").split(";")[0]!="application/json":
                return JSONResponse({"detail":"JSON required"},status_code=415)
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        return response

    @app.get("/health")
    def health():
        return {"status":"ok","ai":bool(cfg.groq),"livekit":cfg.transport,"speech":cfg.speech,"database":database.engine()}

    @app.get("/mode",response_class=PlainTextResponse)
    def mode():
        return MODEL if cfg.groq else "Local demo"

    def guest_id(request: Request,response: Response):
        guest,raw=guests.resolve(request.cookies.get(guests.COOKIE),request.url.path=="/reset")
        if raw:
            response.set_cookie(guests.COOKIE,raw,max_age=guests.TTL,httponly=True,
                                samesite="strict",secure=request.url.scheme=="https",path="/")
        return guest

    @app.post("/reset")
    def reset(guest: str=Depends(guest_id)):
        return {"reset":True}

    @app.post("/chat")
    def chat(body: Message,guest: str=Depends(guest_id)):
        return handler(body.message,cfg.groq,body.order,body.language,body.lastLanguage,body.token,body.detail,guest=guest)

    @app.post("/call")
    async def call(body: Session,guest: str=Depends(guest_id)):
        if not cfg.groq or cfg.transport=="incomplete" or cfg.speech=="missing":
            raise HTTPException(503,"Check voice provider configuration")
        import voice
        try:
            return await voice.connect(partial(handler,guest=guest),cfg,body.order,body.language,body.lastLanguage,
                                 "hi" if body.locale=="hi-IN" else "en",body.fast)
        except Exception as exc:
            print("Voice setup failed:",type(exc).__name__,flush=True)
            raise HTTPException(503,"Voice connection unavailable") from None

    @app.get("/",include_in_schema=False)
    def legacy():
        return FileResponse(ROOT/"index.html")

    @app.get("/{asset}",include_in_schema=False)
    def asset(asset:str):
        if asset not in ("call.js","livekit.js"):
            raise HTTPException(404)
        return FileResponse(ROOT/asset,media_type="application/javascript")
    return app
