"""The HTTP API. Prompts are kept in memory only: never written to disk and never logged."""

import json
import os
from functools import lru_cache

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, model_validator
from starlette.exceptions import HTTPException

from .explain import build_result, load_sources
from .extract import ExtractionError, extract
from .features import Features
from .regions import REGIONS
from .simulate import DATA, load_connections, simulate

MAX_PROMPT = 500
LOCAL_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"

UNCLEAR = (
    "I couldn't find a situation in that. Try describing something a person does, feels or notices, "
    'for example "riding a bike in the rain".'
)
SELF_HARM = (
    "It sounds like you might be going through something very hard. You don't have to face it alone. "
    "If you are in danger right now, call your local emergency services. In the US you can call or "
    "text 988 at any time. For other countries, findahelpline.com lists free, confidential support."
)

app = FastAPI(title="BrainScope", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("BRAINSCOPE_ORIGINS", LOCAL_ORIGINS).split(","),
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# Extracted features by prompt, kept until the server restarts.
feature_cache: dict[str, Features] = {}


@lru_cache
def load_examples() -> dict[str, dict]:
    return json.loads((DATA / "examples.json").read_text())


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    prompt: str | None = None
    example_id: str | None = None

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.prompt is None) == (self.example_id is None):
            raise ValueError("Send either a prompt or an example_id")
        return self


def error(status: int, code: str, message: str, retryable: bool = False) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "retryable": retryable}}
    return JSONResponse(body, status_code=status)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    return error(422, "invalid_request", "Send either a prompt or an example_id.")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return error(exc.status_code, "not_found" if exc.status_code == 404 else "http_error", str(exc.detail))


@app.exception_handler(Exception)
async def unexpected(request: Request, exc: Exception):
    return error(500, "server_error", "Something went wrong on the server. Please try again.", True)


@app.post("/api/simulate")
def post_simulate(body: SimulateRequest):
    if body.example_id is not None:
        example = load_examples().get(body.example_id)
        if example is None:
            return error(404, "unknown_example", "That example does not exist.")
        features = Features(**example["features"])
    else:
        prompt = body.prompt.strip()
        if not prompt:
            return error(422, "empty_prompt", "Type a situation first.")
        if len(prompt) > MAX_PROMPT:
            return error(422, "prompt_too_long", f"Use {MAX_PROMPT} characters or fewer.")
        key = prompt.lower()
        features = feature_cache.get(key)
        if features is None:
            try:
                features = extract(prompt)
            except ExtractionError as exc:
                return error(exc.http_status, exc.code, exc.message, exc.retryable)
            feature_cache[key] = features
    if features.status == "self_harm":
        return error(422, "self_harm", SELF_HARM)
    if features.status == "unclear":
        return error(422, "unclear", UNCLEAR)
    result = build_result(simulate(features))
    return Response(json.dumps(result, separators=(",", ":")), media_type="application/json")


@app.get("/api/regions")
def get_regions():
    return {
        "regions": [
            {
                "id": r.id, "name": r.name, "job": r.job, "baseline": r.baseline,
                "time_constant_ms": r.tau_ms, "reads": r.reads,
                "sources": [{"id": s, **load_sources()[s]} for s in r.sources],
            }
            for r in REGIONS.values()
        ],
        "connections": [
            {
                "source": c.source, "target": c.target, "type": c.type, "strength": c.strength,
                "delay_steps": c.delay_steps, "signals": c.signals, "crossing": c.crossing,
                "modulatory": c.modulatory, "strength_basis": c.strength_basis,
                "sources": c.source_ids,
            }
            for c in load_connections()
        ],
    }


@app.get("/api/examples")
def get_examples():
    return [{"id": key, "text": value["prompt"]} for key, value in load_examples().items()]
