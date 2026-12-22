"""HTTP boundary. FastAPI models describe the same bodies used for runtime validation."""

import json
import math
import os
import re
from decimal import Decimal, DecimalException
from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, FastAPI, Header, Path, Query, Request, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from . import auth, store
from . import models as m
from .db import Failure, connect, instance

GEN = "X-Picross-Generation"
PUBLIC = {"register", "login", "recover", "live", "ready"}
LISTS = {"puzzles", "history", "conflicts"}
app = FastAPI(
    title="Picross Save Sync", version="4.0", docs_url=None, redoc_url=None, openapi_url="/openapi.json"
)
app.router.redirect_slashes = False


def invalid(_value=None):
    raise ValueError("invalid JSON")


def pairs(items):
    obj = dict(items)
    if len(obj) != len(items):
        invalid()
    return obj


def number(text):
    value = Decimal(text)
    if value == value.to_integral_value() and value.copy_abs() <= m.MAX_INT:
        return int(value)
    result = float(value)
    if not math.isfinite(result):
        invalid()
    return result


def parse(raw):
    try:
        obj = json.loads(
            raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=invalid, parse_float=number
        )
        # Python accepts unpaired escaped surrogates; they are not Unicode scalar values.
        if b"\\u" in raw:
            json.dumps(obj, ensure_ascii=False).encode("utf-8")
        return obj
    except (ValueError, RecursionError, DecimalException, OverflowError):
        raise Failure(400, "malformed_json") from None


class WireRoute(APIRoute):
    def get_route_handler(self):
        endpoint = super().get_route_handler()

        async def checked(request):
            params = request.query_params
            allowed = {"cursor", "limit"} if self.name.removeprefix("space_") in LISTS else set()
            if set(params) - allowed or len(params.multi_items()) != len(params):
                raise Failure(422, "invalid_request")
            if "limit" in params and not re.fullmatch(r"[1-9][0-9]?|100", params["limit"]):
                raise Failure(422, "invalid_request")
            if self.name not in PUBLIC:
                header = request.headers.get(GEN, "")
                if not re.fullmatch(
                    r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", header
                ):
                    raise Failure(422, "invalid_request")
                if header != str(request.state.instance["generation"]):
                    raise Failure(409, "server_generation_changed")
            needs_body = request.method == "POST" and self.name != "logout"
            cap = (16 << 20) if self.name in ("mutation", "space_mutation", "typed_mutation", "timed_mutation") else (16 << 10)
            size = request.headers.get("content-length")
            if size and (not size.isascii() or not size.isdigit() or len(size) > 12 or int(size) > cap):
                raise Failure(413, "payload_too_large")
            raw = bytearray()
            async for chunk in request.stream():
                if len(raw) + len(chunk) > cap:
                    raise Failure(413, "payload_too_large")
                raw.extend(chunk)
            if needs_body:
                if (
                    request.headers.get("content-type", "").partition(";")[0].strip().lower()
                    != "application/json"
                    or request.headers.get("content-encoding", "identity").lower() != "identity"
                ):
                    raise Failure(415, "unsupported_media_type")
                request.state.raw = bytes(raw)
                # Supply the bounded bytes and strict parse to FastAPI's body/model reader.
                request._body = request.state.raw
                request._json = parse(request.state.raw)
            elif raw:
                raise Failure(422, "invalid_request")
            return await endpoint(request)

        return checked


def current_instance():
    with connect() as db:
        return instance(db)


origins = [v for v in os.environ.get("SYNC_ORIGINS", "").split(",") if v]
if "*" in origins:
    raise ValueError("Configure exact Web origins")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type", GEN],
    expose_headers=[GEN, "Retry-After"],
)


@app.middleware("http")
async def metadata(request, call_next):
    generation = None
    try:
        if request.url.path.startswith(("/v1/", "/v2/", "/v3/", "/v4/")):
            request.state.instance = await run_in_threadpool(current_instance)
            generation = str(request.state.instance["generation"])
        response = await call_next(request)
    except (psycopg.Error, Failure):
        response = JSONResponse({"code": "unavailable"}, 503)
    response.headers["Cache-Control"] = "no-store"
    if generation:
        response.headers[GEN] = generation
    return response


@app.exception_handler(Failure)
async def failure(request, exc):
    return JSONResponse({"code": exc.code}, exc.status, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def bad_shape(request, exc):
    return JSONResponse({"code": "invalid_request"}, 422)


@app.exception_handler(HTTPException)
async def unknown(request, exc):
    return JSONResponse({"code": "not_found"}, 404)


health = APIRouter(route_class=WireRoute)


@health.get("/health/live", response_model=m.Health)
def live():
    return {"status": "ok"}


@health.get("/health/ready", response_model=m.Health, responses={503: {"model": m.Health}})
def ready():
    try:
        current_instance()
    except (psycopg.Error, Failure):
        return JSONResponse({"status": "unavailable"}, 503)
    return {"status": "ok"}


def require_headers(
    generation: Annotated[m.Uuid, Header(alias=GEN)],
    bearer: Annotated[HTTPAuthorizationCredentials | None, Security(HTTPBearer(auto_error=False))],
):
    # WireRoute validates generation. The session lookup runs inside the operation's transaction.
    if not bearer:
        raise auth.denied()


errors = {s: {"model": m.Error} for s in (400, 401, 404, 409, 413, 415, 422, 429, 503)}
public = APIRouter(prefix="/v1/auth", route_class=WireRoute, responses=errors)
private = APIRouter(
    prefix="/v1", route_class=WireRoute, responses=errors, dependencies=[Depends(require_headers)]
)


def authenticate(request, body, operation):
    auth.throttle(body.username, request.client.host)
    with connect() as db:
        return operation(db, body)


@public.post("/register", status_code=201, response_model=m.Session)
def register(request: Request, body: m.Register):
    return authenticate(request, body, auth.register)


@public.post("/login", response_model=m.Session)
def login(request: Request, body: m.Login):
    return authenticate(request, body, auth.login)


@public.post("/recover", response_model=m.Recovery)
def recover(request: Request, body: m.Recover):
    return authenticate(request, body, auth.recover)


@private.post("/auth/logout", status_code=204)
def logout(request: Request):
    with connect() as db:
        device = auth.session(db, request)
        auth.throttle(device["username"], request.client.host)
        db.execute("UPDATE devices SET token=NULL WHERE device_id=%s", (device["device_id"],))
    return Response(status_code=204)


@private.post("/auth/recovery-code", response_model=m.Recovery)
def recovery_code(request: Request, body: m.Confirm):
    with connect() as db:
        device = auth.session(db, request)
        auth.throttle(device["username"], request.client.host)
        return auth.rotate(db, device, body)


@private.get("/account", response_model=m.Account)
def account(request: Request):
    with connect() as db:
        return auth.info(auth.session(db, request))


@private.get("/device/checkpoint", response_model=m.Checkpoint)
def checkpoint(request: Request):
    with connect() as db:
        return store.checkpoint(auth.session(db, request))


@private.post("/device/abandon", response_model=m.Checkpoint)
def abandon(request: Request, body: m.Abandon):
    with connect() as db:
        return store.abandon(db, auth.session(db, request), body)


def pagination(
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
    cursor: Annotated[str | None, Query(min_length=1, max_length=1024)] = None,
):
    if cursor is not None and not re.fullmatch(r"[A-Za-z0-9_-]{1,1024}", cursor):
        raise Failure(422, "invalid_request")


@private.get("/puzzles", response_model=m.Page[m.Inventory], dependencies=[Depends(pagination)])
def puzzles(request: Request):
    with connect() as db:
        return store.page(db, auth.session(db, request), request)


@private.get("/puzzles/{puzzle}", response_model=m.Record)
def current(request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.version(db, (auth.session(db, request)["account_id"], "", puzzle))


@private.get(
    "/puzzles/{puzzle}/history", response_model=m.Page[m.Summary], dependencies=[Depends(pagination)]
)
def history(request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.page(db, auth.session(db, request), request, puzzle, "history")


@private.get("/puzzles/{puzzle}/history/{revision}", response_model=m.Record)
def previous(request: Request, puzzle: m.PuzzleId, revision: Annotated[int, Path(ge=1, le=m.MAX_INT)]):
    with connect() as db:
        return store.version(db, (auth.session(db, request)["account_id"], "", puzzle), revision)


@private.get(
    "/puzzles/{puzzle}/conflicts",
    response_model=m.Page[m.CandidateSummary],
    dependencies=[Depends(pagination)],
)
def conflicts(request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.page(db, auth.session(db, request), request, puzzle, "conflicts")


@private.get("/puzzles/{puzzle}/conflicts/{candidate_id}", response_model=m.Candidate)
def conflict(request: Request, puzzle: m.PuzzleId, candidate_id: m.Uuid):
    with connect() as db:
        return store.candidate(db, (auth.session(db, request)["account_id"], "", puzzle), candidate_id)


@private.post(
    "/puzzles/{puzzle}/mutations", response_model=m.Mutation, responses={409: {"model": m.Mutation | m.Error}}
)
def mutation(request: Request, puzzle: m.PuzzleId, body: m.MutationRequest):
    with connect() as db:
        return store.mutate(db, auth.session(db, request), puzzle, body, request)


scoped = APIRouter(prefix="/v2/spaces/{space}", route_class=WireRoute, responses=errors,
                   dependencies=[Depends(require_headers)])


def space_key(db, request, space, puzzle):
    device = scoped_identity(db, request, space)
    return device["account_id"], device["progress_space"], puzzle


def timed_route(request):
    return request.url.path.startswith("/v4/")


def scoped_identity(db, request, space):
    # v4 reads and writes the same progress rows and device watermark as v3.
    storage_space = "/v3/" + space if request.url.path.startswith(("/v3/", "/v4/")) else space
    device = store.scoped_device(db, auth.session(db, request), storage_space)
    return {**device, "protocol": 4} if timed_route(request) else device


@scoped.get("/device/checkpoint", response_model=m.SpaceCheckpoint)
def space_checkpoint(space: m.Space, request: Request):
    with connect() as db:
        return store.checkpoint(scoped_identity(db, request, space))


@scoped.post("/device/abandon", response_model=m.SpaceCheckpoint)
def space_abandon(space: m.Space, request: Request, body: m.SpaceAbandon):
    with connect() as db:
        if body.progress_space != space:
            raise Failure(422, "invalid_request")
        return store.abandon(db, scoped_identity(db, request, space), body)


@scoped.get("/puzzles", response_model=m.SpacePage[m.Inventory], dependencies=[Depends(pagination)])
def space_puzzles(space: m.Space, request: Request):
    with connect() as db:
        return store.page(db, scoped_identity(db, request, space), request)


@scoped.get("/puzzles/{puzzle}", response_model=m.SpaceRecord, response_model_exclude_unset=True)
def space_current(space: m.Space, request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.version(db, space_key(db, request, space, puzzle), timed=timed_route(request))


@scoped.get(
    "/puzzles/{puzzle}/history", response_model=m.SpacePage[m.Summary], dependencies=[Depends(pagination)]
)
def space_history(space: m.Space, request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.page(db, scoped_identity(db, request, space), request, puzzle, "history")


@scoped.get("/puzzles/{puzzle}/history/{revision}", response_model=m.SpaceRecord, response_model_exclude_unset=True)
def space_previous(space: m.Space, request: Request, puzzle: m.PuzzleId, revision: Annotated[int, Path(ge=1, le=m.MAX_INT)]):
    with connect() as db:
        return store.version(db, space_key(db, request, space, puzzle), revision, timed=timed_route(request))


@scoped.get(
    "/puzzles/{puzzle}/conflicts",
    response_model=m.SpacePage[m.CandidateSummary],
    dependencies=[Depends(pagination)],
)
def space_conflicts(space: m.Space, request: Request, puzzle: m.PuzzleId):
    with connect() as db:
        return store.page(db, scoped_identity(db, request, space), request, puzzle, "conflicts")


@scoped.get("/puzzles/{puzzle}/conflicts/{candidate_id}", response_model=m.SpaceCandidate, response_model_exclude_unset=True)
def space_conflict(space: m.Space, request: Request, puzzle: m.PuzzleId, candidate_id: m.Uuid):
    with connect() as db:
        return store.candidate(db, space_key(db, request, space, puzzle), candidate_id, timed=timed_route(request))


@scoped.post(
    "/puzzles/{puzzle}/mutations", response_model=m.SpaceMutation, responses={409: {"model": m.SpaceMutation | m.Error}}
)
def space_mutation(space: m.Space, request: Request, puzzle: m.PuzzleId, body: m.SpaceMutationRequest):
    with connect() as db:
        if body.progress_space != space or (body.operation == "snapshot" and body.save.progress_space != space):
            raise Failure(422, "invalid_request")
        return store.mutate(db, scoped_identity(db, request, space), puzzle, body, request)


typed = APIRouter(prefix="/v3/spaces/{space}", route_class=WireRoute, responses=errors,
                  dependencies=[Depends(require_headers)])
for path, handler, model in (
    ("/device/checkpoint", space_checkpoint, m.TypedCheckpoint),
    ("/puzzles", space_puzzles, m.SpacePage[m.Inventory]),
    ("/puzzles/{puzzle}", space_current, m.TypedRecord),
    ("/puzzles/{puzzle}/history", space_history, m.SpacePage[m.Summary]),
    ("/puzzles/{puzzle}/history/{revision}", space_previous, m.TypedRecord),
    ("/puzzles/{puzzle}/conflicts", space_conflicts, m.SpacePage[m.CandidateSummary]),
    ("/puzzles/{puzzle}/conflicts/{candidate_id}", space_conflict, m.TypedCandidate),
):
    typed.add_api_route(path, handler, methods=["GET"], response_model=model,
                        response_model_exclude_unset=True,
                        dependencies=[Depends(pagination)] if handler.__name__.removeprefix("space_") in LISTS else [])


@typed.post("/device/abandon", response_model=m.TypedCheckpoint)
def typed_abandon(space: m.Space, request: Request, body: m.TypedAbandon):
    return space_abandon(space, request, body)


@typed.post("/puzzles/{puzzle}/mutations", response_model=m.TypedMutation,
            responses={409: {"model": m.TypedMutation | m.Error}})
def typed_mutation(space: m.Space, request: Request, puzzle: m.PuzzleId, body: m.TypedMutationRequest):
    return space_mutation(space, request, puzzle, body)


# v4: the v3 progress space plus attempt time and append-only completions.
timed = APIRouter(prefix="/v4/spaces/{space}", route_class=WireRoute, responses=errors,
                  dependencies=[Depends(require_headers)])
for path, handler, model in (
    ("/device/checkpoint", space_checkpoint, m.TimedCheckpoint),
    ("/puzzles", space_puzzles, m.SpacePage[m.Inventory]),
    ("/puzzles/{puzzle}", space_current, m.TimedRecord),
    ("/puzzles/{puzzle}/history", space_history, m.SpacePage[m.Summary]),
    ("/puzzles/{puzzle}/history/{revision}", space_previous, m.TimedRecord),
    ("/puzzles/{puzzle}/conflicts", space_conflicts, m.SpacePage[m.CandidateSummary]),
    ("/puzzles/{puzzle}/conflicts/{candidate_id}", space_conflict, m.TimedCandidate),
):
    timed.add_api_route(path, handler, methods=["GET"], response_model=model,
                        response_model_exclude_unset=True,
                        dependencies=[Depends(pagination)] if handler.__name__.removeprefix("space_") in LISTS else [])


@timed.post("/device/abandon", response_model=m.TimedCheckpoint)
def timed_abandon(space: m.Space, request: Request, body: m.TimedAbandon):
    return space_abandon(space, request, body)


@timed.post("/puzzles/{puzzle}/mutations", response_model=m.TimedMutation,
            responses={409: {"model": m.TimedMutation | m.Error}})
def timed_mutation(space: m.Space, request: Request, puzzle: m.PuzzleId, body: m.TimedMutationRequest):
    return space_mutation(space, request, puzzle, body)


app.include_router(timed)
app.include_router(typed)
app.include_router(scoped)
app.include_router(health)
app.include_router(public)
app.include_router(private)


def document_headers():
    # FastAPI derives message schemas from the route models. The middleware
    # supplies these response headers for every operation, including failures.
    for path, operations in app.openapi()["paths"].items():
        for operation in operations.values():
            for status, response in operation["responses"].items():
                headers = response.setdefault("headers", {})
                headers["Cache-Control"] = {"required": True, "schema": {"const": "no-store"}}
                if path.startswith(("/v1/", "/v2/", "/v3/", "/v4/")):
                    headers[GEN] = {
                        "required": status != "503",
                        "schema": {"type": "string", "format": "uuid"},
                    }
                if status == "429":
                    headers["Retry-After"] = {"required": True, "schema": {"type": "integer", "minimum": 1}}


document_headers()
