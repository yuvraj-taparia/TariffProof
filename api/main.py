"""TariffProof HTTP API and static web app. Owner: Person 2 (web/ belongs to Person 3).

Run:  uvicorn api.main:app --reload

Security posture (details in SECURITY.md):
- every request body is size-limited, schema-validated and stripped of invisible characters
- unknown fields are rejected, validation errors never echo the input back
- per-client rate limits, strict security headers, same-origin only by default
- no interactive API docs in production, no stack traces in responses
- request bodies are never logged
"""
import concurrent.futures
import contextlib
import json
import logging
import os
import re
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent import guard, vision
from agent.classify import classify, mode
from agent.llm import BudgetExceeded, LLMUnavailable
from api import auth
from api.security import SECURITY_HEADERS, BodySizeLimitMiddleware, RateLimiter, client_ip
from core import search
from shared.sanitize import clean_text

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
EVAL_PATH = ROOT / "eval" / "results.json"

MAX_DESCRIPTION = 2000
MAX_BATCH_DESCRIPTION = 1000
MAX_BATCH_ITEMS = 200
MAX_BODY_BYTES = 512 * 1024

# Batch items run on one shared, bounded pool so a burst of uploads cannot spawn unbounded threads.
BATCH_WORKERS = 8
BATCH_ITEM_TIMEOUT_S = 45.0
BATCH_DEADLINE_S = 90.0
_batch_pool = concurrent.futures.ThreadPoolExecutor(max_workers=BATCH_WORKERS, thread_name_prefix="batch")

# Council Regulation (EU) 2026/382, checked against European Commission pages on 2 Dec 2026:
# EUR 3 per item, "based on tariff classification and not quantity" (5 T-shirts = EUR 3,
# T-shirts + a watch = EUR 6). We approximate "item" by the distinct 6-digit code; the legal
# definition also looks at description and origin, so this is an estimate, not a calculation.
DUTY_EUR_PER_SUBHEADING = 3.0
DUTY_RULE_NOTE = (
    "Estimate under Council Regulation (EU) 2026/382: EUR 3 per item in a consignment up to "
    "EUR 150, where an item is a distinct tariff classification, not a unit. Items flagged "
    "for review are not counted."
)

log = logging.getLogger("tariffproof")
logging.basicConfig(level=logging.INFO)


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


classify_limiter = RateLimiter(_int_env("RATE_LIMIT_PER_MIN", 30))
batch_limiter = RateLimiter(_int_env("BATCH_RATE_LIMIT_PER_MIN", 3))
photo_limiter = RateLimiter(_int_env("PHOTO_RATE_LIMIT_PER_MIN", 6))

@contextlib.asynccontextmanager
async def _lifespan(_app: FastAPI):
    # First start on a new host: build the ruling index from the bundled corpus in the background.
    # The server answers immediately (mock rulings) and switches to the real index when it is ready.
    threading.Thread(target=_start_up, name="index-build", daemon=True).start()
    try:
        yield
    finally:
        _stopping.set()  # queued warm-up items return at once, so shutdown is not held up


_stopping = threading.Event()


WARM_EXAMPLES = (
    "Kids rain jacket, woven polyester, PU coated",
    "Wireless Bluetooth headphones with microphone",
)


def _start_up() -> None:
    """Build the index, then answer the demo examples once so they are served from memory.

    A restart or redeploy empties the answer cache, and the first live answer takes 5 to 30
    seconds. Warming the examples and the sample catalogue here means a visitor never pays
    that wait for them. Live mode only, real index only, three at a time. Any failure is
    ignored: this is a convenience.

    Cost: about 20 paid agent runs (a few cents) on EVERY process start. On a host that sleeps
    when idle that includes every wake-up, whoever caused it, and MAX_SPEND_USD is counted per
    process, so it does not add up across wakes. Set WARMUP=0 to switch the warm-up off once
    the demo is over.
    """
    try:
        if search.ensure_index() != "sqlite" or mode() != "live" or os.getenv("WARMUP", "1") != "1":
            return
        import csv

        with open(WEB_DIR / "sample.csv", encoding="utf-8", newline="") as handle:
            sample = [row.get("description", "").strip() for row in csv.DictReader(handle)]
        todo = [text for text in (*WARM_EXAMPLES, *sample) if len(text) >= 3][:30]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3, thread_name_prefix="warm") as pool:
            done = sum(1 for _ in pool.map(_warm_one, todo))
        log.info("warm-up finished: %d items", done)
    except Exception as exc:  # never let warm-up affect the service
        log.warning("warm-up stopped: %s", type(exc).__name__)


def _warm_one(description: str) -> None:
    if _stopping.is_set():
        return
    try:
        classify(description)
    except Exception:
        pass


app = FastAPI(title="TariffProof", docs_url=None, redoc_url=None, openapi_url=None, lifespan=_lifespan)
app.add_middleware(BodySizeLimitMiddleware, max_bytes=MAX_BODY_BYTES)

_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if _origins:
    from fastapi.middleware.cors import CORSMiddleware

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Authorization"],
        allow_credentials=False,
    )


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError):
    # Never echo the submitted input back to the client.
    errors = [
        {"field": ".".join(str(part) for part in err.get("loc", ())[1:]), "message": str(err.get("msg", ""))[:200]}
        for err in exc.errors()[:10]
    ]
    return JSONResponse(status_code=422, content={"detail": "Invalid request", "errors": errors})


@app.exception_handler(Exception)
async def unhandled_error(_: Request, exc: Exception):
    log.error("unhandled error: %s", type(exc).__name__)  # type only, no message, no input
    return JSONResponse(status_code=500, content={"detail": "Internal error"})


# ---------- models ----------

class Citation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ruling_id: str = Field(max_length=64)
    title: str = Field(max_length=200)
    snippet: str = Field(max_length=600)
    url: str | None = Field(default=None, max_length=300)


class ClassifyResponse(BaseModel):
    """Mirror of contract/schema.json. Output is validated on the way out as well."""
    model_config = ConfigDict(extra="forbid")
    code6: str | None = Field(pattern=r"^\d{6}$")
    code10: str | None = Field(pattern=r"^\d{10}$")
    confidence: float = Field(ge=0, le=1)
    abstain: bool
    question: str | None = Field(max_length=300)
    reasoning: str = Field(max_length=1500)
    citations: list[Citation] = Field(max_length=5)
    cost_usd: float = Field(ge=0)
    latency_ms: int = Field(ge=0)
    model: str = Field(max_length=100)
    mode: str = Field(pattern=r"^(mock|live)$")
    disclaimer: str = Field(max_length=300)


class ClassifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=3, max_length=MAX_DESCRIPTION)
    answers: dict[str, str] | None = None

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str) -> str:
        value = clean_text(value, MAX_DESCRIPTION)
        if len(value) < 3:
            raise ValueError("description is too short")
        return value

    @field_validator("answers")
    @classmethod
    def _clean_answers(cls, value: dict[str, str] | None) -> dict[str, str] | None:
        if value is None:
            return None
        if len(value) > 5:
            raise ValueError("at most 5 answers")
        return {clean_text(k, 300): clean_text(v, 300) for k, v in value.items()}


class BatchItem(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sku: str | None = Field(default=None, max_length=64)
    description: str = Field(min_length=3, max_length=MAX_BATCH_DESCRIPTION)

    @field_validator("sku")
    @classmethod
    def _clean_sku(cls, value: str | None) -> str | None:
        return clean_text(value, 64) if value is not None else None

    @field_validator("description")
    @classmethod
    def _clean_description(cls, value: str) -> str:
        value = clean_text(value, MAX_BATCH_DESCRIPTION)
        if len(value) < 3:
            raise ValueError("description is too short")
        return value


class BatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[BatchItem] = Field(min_length=1, max_length=MAX_BATCH_ITEMS)


class BatchRow(BaseModel):
    sku: str | None
    description: str
    result: ClassifyResponse


class Parcel(BaseModel):
    distinct_subheadings: int
    needs_review: int
    duty_eur: float
    rule_note: str


class PhotoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # base64 inflates by 4/3; the decoded image is capped again in agent/vision.py
    image: str = Field(min_length=32, max_length=vision.MAX_IMAGE_BYTES * 4 // 3 + 64)


class PhotoResponse(BaseModel):
    description: str | None
    result: ClassifyResponse


class BatchResponse(BaseModel):
    results: list[BatchRow]
    parcel: Parcel


# ---------- helpers ----------

def _limit(limiter: RateLimiter):
    def dependency(request: Request) -> None:
        if not limiter.allow(client_ip(request)):
            raise HTTPException(status_code=429, detail="Too many requests", headers={"Retry-After": "60"})
    return dependency


_FATAL = (BudgetExceeded, LLMUnavailable, NotImplementedError)


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, BudgetExceeded):
        return HTTPException(status_code=503, detail="Demo budget exhausted. Try again later.")
    if isinstance(exc, LLMUnavailable):
        return HTTPException(status_code=503, detail="Model backend is not configured.")
    return HTTPException(status_code=501, detail="Live agent is not implemented yet.")


def _run(description: str, answers: dict[str, str] | None = None) -> dict:
    try:
        return classify(description, answers)
    except _FATAL as exc:
        raise _http_error(exc)


def _failed_item() -> dict:
    """A contract-valid 'needs review' row for a batch item that errored or timed out."""
    result = guard.enforce(
        {"reasoning": "This item could not be classified in time. It is flagged for human review.", "model": "none"},
        search.ruling_exists,
    )
    result["mode"] = mode()
    return result


# ---------- routes ----------

@app.get("/api/auth-config")
def auth_config() -> dict:
    """Public login settings for the browser (Supabase URL + publishable key). Never a secret."""
    return auth.public_config()


@app.get("/api/me")
def me(user: dict | None = Depends(auth.current_user)) -> dict:
    if user is None:
        return {"signed_in": False}
    provider = (user.get("app_metadata") or {}).get("provider")
    return {"signed_in": True, "email": user.get("email"), "provider": provider}


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "mode": mode(), "index": search.backend()}


@app.post("/api/classify", response_model=ClassifyResponse, dependencies=[Depends(auth.current_user), Depends(_limit(classify_limiter))])
def classify_one(req: ClassifyRequest):
    return _run(req.description, req.answers)


@app.post("/api/batch", response_model=BatchResponse, dependencies=[Depends(auth.current_user), Depends(_limit(batch_limiter))])
def classify_batch(req: BatchRequest):
    # Items run concurrently. One slow or failing item never fails the request: it becomes a
    # "needs review" row. Only a missing key or an exhausted budget stops the whole batch.
    deadline = time.monotonic() + BATCH_DEADLINE_S
    futures = [_batch_pool.submit(classify, item.description) for item in req.items]
    rows = []
    fatal: Exception | None = None
    for item, future in zip(req.items, futures):
        try:
            # Every row may use the whole request deadline: capping the first rows earlier
            # made them fail while later rows got more time.
            wait = max(0.0, deadline - time.monotonic())
            result = future.result(timeout=wait)
        except _FATAL as exc:
            fatal = exc
            break
        except Exception as exc:  # timeout or unexpected failure of this one item
            future.cancel()
            log.warning("batch item failed: %s", type(exc).__name__)  # type only, never the input
            result = _failed_item()
        rows.append({"sku": item.sku, "description": item.description, "result": result})
    if fatal is not None:
        for future in futures:
            future.cancel()
        raise _http_error(fatal)

    cleared = {row["result"]["code6"] for row in rows if not row["result"]["abstain"] and row["result"]["code6"]}
    needs_review = sum(1 for row in rows if row["result"]["abstain"])
    return {
        "results": rows,
        "parcel": {
            "distinct_subheadings": len(cleared),
            "needs_review": needs_review,
            "duty_eur": round(len(cleared) * DUTY_EUR_PER_SUBHEADING, 2),
            "rule_note": DUTY_RULE_NOTE,
        },
    }


@app.post("/api/classify-photo", response_model=PhotoResponse, dependencies=[Depends(auth.current_user), Depends(_limit(photo_limiter))])
def classify_photo(req: PhotoRequest):
    """Photo -> description (Nemotron 3.5 Super VL) -> the normal agent. The photo is never stored."""
    started = time.monotonic()
    try:
        description, cost = vision.describe(req.image)
    except vision.BadImage:
        raise HTTPException(status_code=422, detail="Unsupported image. Use a JPEG, PNG or WebP photo under 350 KB.")
    except _FATAL as exc:
        raise _http_error(exc)

    if description is None:
        result = guard.enforce(
            {"reasoning": "No product could be recognised in this photo. Describe the product in text, "
                          "including what it is made of and what it is used for.", "model": vision.vision_model()},
            search.ruling_exists,
        )
        result["mode"] = mode()
    else:
        result = _run(description)
    result["cost_usd"] = round(result["cost_usd"] + cost, 6)
    result["latency_ms"] = int((time.monotonic() - started) * 1000)
    return {"description": description, "result": result}


@app.get("/api/eval")
def eval_results() -> dict:
    """Benchmark results written by core/eval.py. Rendered as text only in the web app."""
    try:
        if EVAL_PATH.is_file() and EVAL_PATH.stat().st_size <= 200_000:
            data = json.loads(EVAL_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except (OSError, ValueError):
        pass
    return {"status": "pending", "arms": []}


# ---------- checkout ----------
# Payment happens on Stripe's hosted checkout page. This service never sees, handles or stores
# card data, and holds no payment secret: the only thing it knows is the public URL of one
# Stripe Payment Link per paid plan, set by the operator as PAY_LINK_<PLAN>. A value that is
# not a Stripe Payment Link is ignored, so a mistyped or hostile setting cannot turn the
# "Pay" button into a redirect to somewhere else.
PAID_PLANS = ("starter", "growth")
_PAY_LINK = re.compile(r"https://buy\.stripe\.com/[A-Za-z0-9_-]{1,120}")


def pay_link(plan: str) -> str | None:
    url = os.getenv(f"PAY_LINK_{plan.upper()}", "").strip()
    return url if _PAY_LINK.fullmatch(url) else None


@app.get("/api/plans")
def plans() -> dict:
    return {"plans": [{"id": plan, "checkout_url": pay_link(plan)} for plan in PAID_PLANS]}


# Static web app last, so /api/* always wins. StaticFiles blocks path traversal.
app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
