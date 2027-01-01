#!/usr/bin/env python3
"""Call the run's model service or its free local model, with the standard library only.

Inside an AI Inventor run this talks to the aii-server proxy through the run's OPENROUTER_* variables.
Outside a run, a base URL on openrouter.ai is refused; a plain OpenRouter client would POST
https://openrouter.ai/api/v1/chat/completions with a real key and the same JSON body.
"""

import argparse
import concurrent.futures
import hashlib
import http.client
import json
import math
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CALLER = "skill:aii-openrouter"
CALLER_HEADER = "X-AII-Caller"
USER_AGENT = "aii-openrouter/1.0"
LOCAL_MODEL = "local-llm"
# The local model's door takes no larger request; a test holds this to the door's own limit.
LOCAL_BODY_CAP = 16 * 1024 * 1024
RETRY_CODES = {408, 429, 500, 502, 503, 504, 529}
RETRY_DELAYS = (2, 4, 8, 16)
MAX_TRIES = 5
# aii-server and the local model's door both give up after 600 s, so this side waits longer.
TIMEOUT_S = 660
MONEY_SHARED = "The money is shared by all experiments of the run."
MISSING_LOCAL = (
    "The local model is not reachable from here: AII_PORT_BASE is not set in this environment."
)
MODEL_PRICE_CODE = "aii_model_price_cannot_fit"


def _is_free_model(model):
    return str(model or "").strip().endswith(":free")


def _is_paid_item(item):
    model = item["model"]
    return model != LOCAL_MODEL and not _is_free_model(model)


class CallRefusedError(Exception):
    """The run refused a call; scope is all items, paid items, only local items, or one model."""

    def __init__(self, message, status=0, code="refused", scope="all"):
        super().__init__(message)
        self.message = str(message)
        self.status = status
        self.code = code
        self.scope = scope


class CallFailedError(Exception):
    """One item failed after its bounded retries."""

    def __init__(self, message, status=0, code="failed", retry_after=None, retryable=None):
        super().__init__(message)
        self.message = str(message)
        self.status = status
        self.code = code
        self.retry_after = retry_after
        self.retryable = retryable


def _json(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _hash(value):
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _settings():
    base = os.environ.get("OPENROUTER_BASE_URL", "").strip().rstrip("/")
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    host = urllib.parse.urlsplit(base).hostname if base else None
    host = host.rstrip(".") if host else host
    if host and (host == "openrouter.ai" or host.endswith(".openrouter.ai")):
        raise CallRefusedError(
            "This script works only inside an AI Inventor run.", code="outside_run"
        )
    if not base:
        raise CallFailedError(
            "OPENROUTER_BASE_URL is not set in this environment.", code="missing_base_url"
        )
    if not key:
        raise CallFailedError(
            "OPENROUTER_API_KEY is not set in this environment.", code="missing_api_key"
        )
    return base, key


def _local_port():
    try:
        return int(os.environ.get("AII_PORT_BASE", "").strip()) + 91
    except ValueError:
        raise CallRefusedError(MISSING_LOCAL, code="local_unreachable", scope="local") from None


# Outside AI Inventor, a plain client sends the same JSON body with:
# POST https://openrouter.ai/api/v1/chat/completions
# Authorization: Bearer <a real OpenRouter key>
def _hide(text: str) -> str:
    """The run's own OpenRouter address and key taken out of server words."""
    text = str(text)
    base = os.environ.get("OPENROUTER_BASE_URL", "").strip().rstrip("/")
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if base:
        parts = urllib.parse.urlsplit(base)
        values = sorted({base, parts.netloc, str(parts.hostname or "")}, key=len, reverse=True)
        for value in values:
            if value:
                text = text.replace(str(value), "[address]")
    if key:
        text = text.replace(str(key), "[key]")
    return text


def _http(url, payload=None, key=None, local=False):
    data = _json(payload).encode("utf-8") if payload is not None else None
    headers = {} if local else {CALLER_HEADER: CALLER}
    headers["User-Agent"] = USER_AGENT
    if data is not None:
        headers["Content-Type"] = "application/json"
    if key is not None:
        headers["Authorization"] = "Bearer " + key
    if local:
        headers.update({"anthropic-version": "2023-06-01", "Content-Length": str(len(data or b""))})
    request = urllib.request.Request(
        url, data=data, headers=headers, method="POST" if data is not None else "GET"
    )
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            request, timeout=TIMEOUT_S
        ) as response:
            return response.status, response.read(), response.headers
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        raise CallFailedError(_hide(str(exc)), code="connection") from exc


def _error(raw, status, headers=None):
    try:
        body = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        body = {}
        raw_text = (
            raw.decode("utf-8", "replace")
            if isinstance(raw, (bytes, bytearray))
            else str(raw or "")
        ).lower()
        if status == 403 and "cloudflare" in raw_text:
            body = {
                "error": {
                    "message": "The model service refused this request with HTTP 403: Cloudflare "
                    "blocked it before reaching the model, likely because the request's program "
                    "name is not allowed (Python-urllib is refused; this tool sends "
                    "aii-openrouter/1.0)."
                }
            }
    if isinstance(body, dict) and isinstance(body.get("error"), dict):
        error = body["error"]
        code = error.get("code", status)
        message = error.get("message", "The model service returned an error.")
        metadata = error.get("metadata") if isinstance(error.get("metadata"), dict) else {}
    elif isinstance(body, dict) and body.get("message"):
        code = body.get("reason", body.get("code", status))
        message = body["message"]
        metadata = body.get("metadata") if isinstance(body.get("metadata"), dict) else {}
    elif isinstance(body, dict) and "error" in body:
        code, message, metadata = status, str(body["error"]), {}
    else:
        code, message, metadata = status, "The model service returned an error.", {}
    retry = headers.get("Retry-After") if headers is not None else None
    try:
        retry = float(retry) if retry is not None else None
    except (TypeError, ValueError):
        retry = None
    return {
        "status": status,
        "code": code,
        "message": _hide(str(message)),
        "metadata": metadata,
        "retry_after": retry,
    }


def _failure(info):
    claimed = info["metadata"].get("retryable")
    return CallFailedError(
        info["message"],
        info["status"],
        info["code"],
        info["retry_after"],
        retryable=claimed if isinstance(claimed, bool) else None,
    )


def _refusal(info, status, *, scope="paid"):
    # A retryable 403 is a wait of a key's own limit, not the run's refusal.
    if status == 401:
        return CallRefusedError(info["message"], status=status, code=info["code"], scope=scope)
    if (
        status == 403
        and info["metadata"].get("limit_source") == "ai_inventor"
        and info["metadata"].get("retryable") is not True
    ):
        if info["code"] == MODEL_PRICE_CODE:
            return CallRefusedError(
                info["message"], status=status, code=info["code"], scope="model"
            )
        return CallRefusedError(info["message"], status=status, code=info["code"], scope=scope)
    return None


def _retryable(failure):
    if failure.retryable is False:
        return False
    if failure.retryable is True:
        return True
    if failure.status == 0 and failure.code == "connection":
        return True
    if failure.status in RETRY_CODES:
        return True
    try:
        return failure.status == 200 and int(failure.code) in RETRY_CODES
    except (TypeError, ValueError):
        return False


def _paid_result(data, model, request_hash):
    if not isinstance(data, dict):
        raise CallFailedError("The model service returned no answer.", 200, "empty")
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    named_cost = usage.get("cost", data.get("cost_usd"))
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        if _is_free_model(model) or named_cost is None:
            raise CallFailedError("The model service returned no answer.", 200, "empty")
        return {
            "id": model,
            "ok": True,
            "request": request_hash,
            "model": data.get("model", model),
            "text": "",
            "finish_reason": None,
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens", 0),
                "completion_tokens": usage.get("completion_tokens", 0),
            },
            "cost_usd": named_cost,
            "message": {},
            "provider": data.get("provider"),
            "logprobs": None,
            "response_id": data.get("id"),
        }
    choice = choices[0]
    message = (choice.get("message") or {}) if isinstance(choice, dict) else {}
    content = message.get("content", "")
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    if not isinstance(content, str):
        content = "" if content is None else str(content)
    if not content and not message.get("tool_calls") and _is_free_model(model):
        raise CallFailedError("The model service returned no text or tool call.", 200, "empty")
    return {
        "id": model,
        "ok": True,
        "request": request_hash,
        "model": data.get("model", model),
        "text": content,
        "finish_reason": choice.get("finish_reason") if isinstance(choice, dict) else None,
        "usage": {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
        },
        "cost_usd": named_cost if named_cost is not None else 0,
        "message": message,
        "provider": data.get("provider"),
        "logprobs": choice.get("logprobs") if isinstance(choice, dict) else None,
        "response_id": data.get("id") if isinstance(data, dict) else None,
    }


def _local_result(data, model, request_hash):
    if not isinstance(data, dict):
        raise CallFailedError("The local model returned no answer.", 200, "empty")
    content = data.get("content", [])
    if isinstance(content, str):
        text, tools = content, False
    elif isinstance(content, list):
        parts = [part for part in content if isinstance(part, dict)]
        text = "".join(str(part.get("text", "")) for part in parts)
        tools = any(part.get("type") == "tool_use" for part in parts)
    else:
        text, tools = "", False
    if not text and not tools:
        raise CallFailedError("The local model returned no text or tool call.", 200, "empty")
    usage = data.get("usage", {})
    return {
        "id": model,
        "ok": True,
        "request": request_hash,
        "model": data.get("model", model),
        "text": text,
        "finish_reason": data.get("stop_reason", data.get("finish_reason")),
        "usage": {
            "prompt_tokens": usage.get("input_tokens", usage.get("prompt_tokens", 0)),
            "completion_tokens": usage.get("output_tokens", usage.get("completion_tokens", 0)),
        },
        "cost_usd": 0,
        "message": {"role": "assistant", "content": text},
    }


def _content(content, pictures):
    """A message's content for the local model: its text, or its parts when one is a picture."""
    if isinstance(content, str):
        return content
    parts = content if isinstance(content, list) and content else [None]
    blocks = [_block(part, pictures) for part in parts]
    if all(block["type"] == "text" for block in blocks):
        return "".join(block["text"] for block in blocks)
    return blocks


def _block(part, pictures):
    kind = part.get("type") if isinstance(part, dict) else None
    if kind == "text" and isinstance(part.get("text"), str):
        return {"type": "text", "text": part["text"]}
    picture = part.get("image_url") if kind == "image_url" and pictures else None
    url = picture.get("url") if isinstance(picture, dict) else picture
    found = re.fullmatch(r"data:(image/[\w.+-]+);base64,([A-Za-z0-9+/=\s]+)", str(url or ""))
    if found is None:
        raise CallFailedError(
            "The local model takes text, and pictures of a user message as base64 data URLs.",
            400,
            "unsupported",
        )
    source = {"type": "base64", "media_type": found[1], "data": "".join(found[2].split())}
    return {"type": "image", "source": source}


def _local_payload(item):
    supported = {"temperature", "top_p", "stop"}
    if set(item) - {"id", "messages", "model", "max_tokens"} - supported:
        raise CallFailedError(
            "The local model cannot take this request; use another model.", 400, "unsupported"
        )
    systems, messages = [], []
    for message in item["messages"]:
        if not isinstance(message, dict) or set(message) - {"role", "content"}:
            raise CallFailedError(
                "The local model takes text system, user and assistant messages.",
                400,
                "unsupported",
            )
        role = message.get("role")
        if role not in {"system", "user", "assistant"}:
            raise CallFailedError(
                "The local model takes text system, user and assistant messages.",
                400,
                "unsupported",
            )
        content = _content(message.get("content"), pictures=role == "user")
        if role == "system":
            systems.append(content)
        else:
            messages.append({"role": role, "content": content})
    payload = {"model": LOCAL_MODEL, "max_tokens": item["max_tokens"], "messages": messages}
    if systems:
        payload["system"] = "\n".join(systems)
    for key in ("temperature", "top_p"):
        if key in item:
            payload[key] = item[key]
    if "stop" in item:
        stop = item["stop"]
        if isinstance(stop, str):
            payload["stop_sequences"] = [stop]
        elif isinstance(stop, (list, tuple)) and all(isinstance(value, str) for value in stop):
            payload["stop_sequences"] = list(stop)
        else:
            raise CallFailedError(
                "The local model takes stop as a string or a list of strings.", 400, "unsupported"
            )
    _check_size(payload)
    return payload


def _check_size(payload):
    """Refuse a local request over the door's limit: the door would only drop the connection."""
    size = len(_json(payload).encode("utf-8"))
    if size <= LOCAL_BODY_CAP:
        return
    contents = [message["content"] for message in payload["messages"]]
    blocks = [block for content in contents if isinstance(content, list) for block in content]
    pictures = [len(block["source"]["data"]) for block in blocks if block["type"] == "image"]
    largest = f"; its largest picture takes {_mib(max(pictures))}" if pictures else ""
    raise CallFailedError(
        f"The request is {_mib(size)}{largest}. The local model takes at most "
        f"{_mib(LOCAL_BODY_CAP)} in one request: send less, or smaller pictures.",
        413,
        "body_too_large",
    )


def _mib(size):
    return f"{size / 1024 / 1024:.2f} MiB"


def _send(payload, model, local=False, settings=None, request_hash=None):
    request_hash = request_hash or _hash(payload)
    if local:
        door = f"127.0.0.1:{_local_port()}"
        url = f"http://{door}/v1/messages"
        key = None
    else:
        door = ""
        base, key = settings if settings is not None else _settings()
        url = base + "/chat/completions"
    for attempt in range(MAX_TRIES):
        failure = None
        try:
            status, raw, headers = _http(url, payload, key=key, local=local)
        except CallFailedError as exc:
            failure = exc
        else:
            if status == 200:
                try:
                    data = json.loads(raw)
                    if isinstance(data, dict) and data.get("error"):
                        failure = _failure(_error(raw, 200, headers))
                    else:
                        return (
                            _local_result(data, model, request_hash)
                            if local
                            else _paid_result(data, model, request_hash)
                        )
                except (ValueError, UnicodeDecodeError):
                    failure = CallFailedError(
                        "The model service returned invalid JSON.", 200, "bad_response"
                    )
                except CallFailedError as exc:
                    failure = exc
            else:
                info = _error(raw, status, headers)
                refused = _refusal(info, status, scope="local" if local else "paid")
                if refused:
                    raise refused
                if local and status == 429 and info["code"] == "token_cap":
                    raise CallRefusedError(
                        info["message"], status=status, code=info["code"], scope="local"
                    )
                failure = _failure(info)
        if failure is None:
            raise CallFailedError("The model service returned an error.", 200, "bad_response")
        if _retryable(failure) and attempt < MAX_TRIES - 1:
            delay = RETRY_DELAYS[attempt]
            delay = (
                max(delay, min(60.0, failure.retry_after))
                if failure.retry_after is not None
                else delay + random.random()
            )
            time.sleep(delay)
            continue
        if local and failure.code == "connection":
            raise CallRefusedError(
                f"The local model is not reachable from here: nothing answers on {door}.",
                code="local_unreachable",
                scope="local",
            )
        raise failure
    raise CallFailedError("The model service returned an error.")


def _item(raw, default_model, default_tokens, where="item"):
    item_id = raw.get("id") if isinstance(raw, dict) else None
    if not isinstance(item_id, str) or not item_id.strip():
        raise ValueError(f"{where} must be an object with a non-empty string id")
    messages = raw.get("messages")
    if (
        not isinstance(messages, list)
        or not messages
        or not all(isinstance(message, dict) for message in messages)
    ):
        raise ValueError(f"{where} needs messages as a non-empty list of objects")
    model = raw.get("model", default_model)
    if not isinstance(model, str) or not model.strip():
        raise ValueError(f"{where} needs a non-empty string model")
    max_tokens = raw.get("max_tokens", default_tokens)
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens <= 0:
        raise ValueError(f"{where} needs max_tokens as a positive integer")
    extras = {
        key: value
        for key, value in raw.items()
        if key not in {"id", "messages", "model", "max_tokens"}
    }
    return {"id": item_id, "messages": messages, "model": model, "max_tokens": max_tokens, **extras}


def _read_items(path, default_model, default_tokens):
    items, seen = [], set()
    for number, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except ValueError as exc:
            raise ValueError(f"line {number} of {path} is not valid JSON") from exc
        item = _item(raw, default_model, default_tokens, f"line {number} of {path}")
        if item["id"] in seen:
            raise ValueError("duplicate id {!r} on line {} of {}".format(item["id"], number, path))
        seen.add(item["id"])
        items.append(item)
    return items


def _payload_for(item):
    if item["model"] == LOCAL_MODEL:
        return _local_payload(item)
    payload = {
        "model": item["model"],
        "messages": item["messages"],
        "max_tokens": item["max_tokens"],
    }
    payload.update(
        {
            key: value
            for key, value in item.items()
            if key not in {"id", "messages", "model", "max_tokens"}
        }
    )
    return payload


def _existing(path):
    records, good = [], set()
    if not path.exists():
        return records, good
    lines = path.read_bytes().splitlines(keepends=True)
    for index, line in enumerate(lines):
        if not line.endswith(b"\n"):
            continue
        try:
            record = json.loads(line)
        except (ValueError, UnicodeDecodeError) as exc:
            if index == len(lines) - 1:
                continue
            raise ValueError(f"invalid JSON in output file on line {index + 1}") from exc
        if isinstance(record, dict) and isinstance(record.get("id"), str):
            records.append(record)
            if record.get("ok") is True and isinstance(record.get("request"), str):
                good.add((record["id"], record["request"]))
    return records, good


def _trim_torn(path):
    if not path.exists():
        return
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        with path.open("r+b") as handle:
            handle.truncate(raw.rfind(b"\n") + 1)
            handle.flush()
            os.fsync(handle.fileno())


def _append(path, record):
    with path.open("a", encoding="utf-8", errors="backslashreplace") as handle:
        handle.write(_json(record) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def _check_parallel(parallel):
    if not isinstance(parallel, int) or isinstance(parallel, bool) or not 1 <= parallel <= 32:
        raise ValueError("parallel must be between 1 and 32")


def _failure_record(item_id, request_hash, exc):
    return {
        "id": item_id,
        "ok": False,
        "request": request_hash,
        "error": {"status": exc.status, "code": exc.code, "message": exc.message},
    }


def _batch(items, out_path, parallel):
    path = Path(out_path)
    _, good = _existing(path)
    prepared = []
    for item in items:
        try:
            payload = _payload_for(item)
            request_hash, error = _hash(payload), None
        except CallFailedError as exc:
            payload, error = None, exc
            request_hash = _hash({key: value for key, value in item.items() if key != "id"})
        if payload is not None and (item["id"], request_hash) in good:
            continue
        prepared.append({"item": item, "payload": payload, "hash": request_hash, "error": error})
    skipped = len(items) - len(prepared)
    pending = [entry["item"] for entry in prepared]
    settings = (
        _settings() if pending and any(item["model"] != LOCAL_MODEL for item in pending) else None
    )
    if prepared:
        path.parent.mkdir(parents=True, exist_ok=True)
        _trim_torn(path)
    lock = threading.Lock()
    stop_paid = threading.Event()
    stop_local = threading.Event()
    local_slots = threading.BoundedSemaphore(2)
    state = {
        "done": 0,
        "skipped": skipped,
        "failed": 0,
        "money_failed": 0,
        "unsent": 0,
        "cost": 0.0,
        "refusal": None,
        "price_refusals": {},
        "settings": settings,
    }

    def blocked(item, local):
        if local and stop_local.is_set():
            return True
        return stop_paid.is_set() and _is_paid_item(item)

    def note_refusal(exc):
        with lock:
            if state["refusal"] is None:
                state["refusal"] = exc
        if exc.scope == "local":
            stop_local.set()
        elif exc.scope == "paid":
            stop_paid.set()

    def record_failure(item, request_hash, exc, *, money=False):
        with lock:
            _append(path, _failure_record(item["id"], request_hash, exc))
            state["failed"] += 1
            if money:
                state["money_failed"] += 1

    def note_model_refusal(item, request_hash, exc):
        with lock:
            first = state["price_refusals"].get(item["model"])
            if first is None:
                state["price_refusals"][item["model"]] = exc
                first = exc
            _append(path, _failure_record(item["id"], request_hash, first))
            state["failed"] += 1
            state["money_failed"] += 1

    def worker(entry):
        item, local = entry["item"], entry["item"]["model"] == LOCAL_MODEL
        if blocked(item, local):
            with lock:
                state["unsent"] += 1
            return
        first = state["price_refusals"].get(item["model"])
        if first is not None:
            record_failure(item, entry["hash"], first, money=True)
            return
        if entry["error"] is not None:
            with lock:
                if blocked(item, local):
                    state["unsent"] += 1
                    return
                first = state["price_refusals"].get(item["model"])
                if first is not None:
                    _append(path, _failure_record(item["id"], entry["hash"], first))
                    state["failed"] += 1
                    state["money_failed"] += 1
                    return
                _append(path, _failure_record(item["id"], entry["hash"], entry["error"]))
                state["failed"] += 1
            return
        if local:
            local_slots.acquire()
        try:
            if blocked(item, local):
                with lock:
                    state["unsent"] += 1
                return
            first = state["price_refusals"].get(item["model"])
            if first is not None:
                record_failure(item, entry["hash"], first, money=True)
                return
            try:
                result = _send(
                    entry["payload"],
                    item["model"],
                    local=local,
                    settings=None if local else settings,
                    request_hash=entry["hash"],
                )
            except CallRefusedError as exc:
                if exc.scope == "model":
                    note_model_refusal(item, entry["hash"], exc)
                    return
                note_refusal(exc)
                return
            except CallFailedError as exc:
                record_failure(item, entry["hash"], exc)
                return
            result["id"] = item["id"]
            with lock:
                _append(path, result)
                state["done"] += 1
                state["cost"] += float(result.get("cost_usd") or 0)
        finally:
            if local:
                local_slots.release()

    if prepared:
        with concurrent.futures.ThreadPoolExecutor(max_workers=parallel) as pool:
            list(pool.map(worker, prepared))
    return state


def _price(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    # OpenRouter's "-1" is its "price varies" sentinel for meta-routers,
    # not a negative price.
    if number < 0 or not math.isfinite(number):
        return None
    return number


def _fetch_json(url, key):
    status, raw, headers = _http(url, key=key)
    if status != 200:
        info = _error(raw, status, headers)
        refused = _refusal(info, status)
        if refused:
            raise refused
        raise CallFailedError(info["message"], status=status, code=info["code"])
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeDecodeError) as exc:
        raise CallFailedError(
            "The model service returned invalid JSON.", status=status, code="bad_response"
        ) from exc
    if not isinstance(data, dict):
        raise CallFailedError(
            "The model service returned an unexpected response.", status=status, code="bad_response"
        )
    return data


def _fetch_models(base, key):
    entries = _fetch_json(base + "/models", key).get("data")
    if not isinstance(entries, list):
        raise CallFailedError(
            "The model service returned an unexpected model list.", 200, "bad_response"
        )
    return [
        entry for entry in entries if isinstance(entry, dict) and isinstance(entry.get("id"), str)
    ]


def _fetch_budget(base, key):
    entry = _fetch_json(base + "/key", key).get("data")
    if not isinstance(entry, dict):
        raise CallFailedError(
            "The model service returned an unexpected key response.", 200, "bad_response"
        )
    try:
        spent, limit = float(entry.get("usage") or 0), float(entry.get("limit") or 0)
        remaining = entry.get("limit_remaining")
        remaining = float(remaining) if remaining is not None else max(0.0, limit - spent)
    except (TypeError, ValueError) as exc:
        raise CallFailedError(
            "The model service returned an unexpected key response.", 200, "bad_response"
        ) from exc
    phase = entry.get("aii_phase")
    return {
        "spent": spent,
        "limit": limit,
        "remaining": remaining,
        "phase": _hide(phase) if isinstance(phase, str) else "",
    }


def _models(words, limit):
    if limit < 1:
        raise ValueError("--limit must be a positive integer")
    base, key = _settings()
    rows = []
    for entry in _fetch_models(base, key):
        pricing = entry.get("pricing") or {}
        prompt, completion = _price(pricing.get("prompt")), _price(pricing.get("completion"))
        model_id, name = entry["id"], str(entry.get("name", ""))
        if words and any(word.lower() not in (model_id + " " + name).lower() for word in words):
            continue
        unpriced = prompt is None or completion is None
        rows.append(
            (
                unpriced,
                prompt or 0.0,
                completion or 0.0,
                model_id,
                prompt,
                completion,
                entry.get("context_length", "unknown"),
            )
        )
    rows.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    lines = ["local-llm  free, not counted  context=unknown  input=$0.0000/M  output=$0.0000/M"]
    for unpriced, _prompt, _completion, model_id, prompt, completion, context in rows[:limit]:
        if unpriced:
            lines.append(f"{model_id}  context={context}  price=unknown")
            continue
        lines.append(
            f"{model_id}  context={context}  "
            f"input=${prompt * 1_000_000:.4f}/M  output=${completion * 1_000_000:.4f}/M"
        )
    return lines


def _budget():
    base, key = _settings()
    data = _fetch_budget(base, key)
    line = "spent_usd={:.6f} limit_usd={:.6f} remaining_usd={:.6f}".format(
        data["spent"], data["limit"], data["remaining"]
    )
    if data["phase"]:
        line += f" pot={data['phase']}"
    print(line)
    print(MONEY_SHARED)
    return data


TEMPLATE_TOKENS_PER_MESSAGE = 16


def _provider_prices(base, key, model, prompt_price, completion_price):
    """The highest listed provider prices for the model, at least the catalog price."""
    path = urllib.parse.quote(model, safe="/")
    try:
        data = _fetch_json(f"{base}/models/{path}/endpoints", key)
    except CallFailedError:
        return prompt_price, completion_price
    body = data.get("data")
    endpoints = body.get("endpoints") if isinstance(body, dict) else body
    if not isinstance(endpoints, list):
        return prompt_price, completion_price
    prompts, completions = [], []
    for endpoint in endpoints:
        pricing = endpoint.get("pricing") if isinstance(endpoint, dict) else None
        if not isinstance(pricing, dict):
            continue
        prompt = _price(pricing.get("prompt"))
        completion = _price(pricing.get("completion"))
        if prompt is not None and completion is not None:
            prompts.append(prompt)
            completions.append(completion)
    if not prompts:
        return prompt_price, completion_price
    return max(prompt_price, *prompts), max(completion_price, *completions)


def _estimate(items, out_path):
    _, good = _existing(Path(out_path))
    base, key = _settings()
    catalog = {entry["id"]: entry for entry in _fetch_models(base, key)}
    budget = _fetch_budget(base, key)
    prepared = []
    for item in items:
        try:
            request_hash = _hash(_payload_for(item))
        except CallFailedError:
            request_hash = _hash({key: value for key, value in item.items() if key != "id"})
        if (item["id"], request_hash) not in good:
            prepared.append(item)
    prices = {}
    for model in sorted({item["model"] for item in prepared if item["model"] != LOCAL_MODEL}):
        pricing = (catalog.get(model) or {}).get("pricing") or {}
        prompt_price, completion_price = (
            _price(pricing.get("prompt")),
            _price(pricing.get("completion")),
        )
        if prompt_price is None or completion_price is None:
            raise CallFailedError(
                f"OpenRouter publishes no price for {model}; its cost cannot be estimated.",
                200,
                "price_unknown",
            )
        if prompt_price or completion_price:
            prompt_price, completion_price = _provider_prices(
                base, key, model, prompt_price, completion_price
            )
        prices[model] = (prompt_price, completion_price)
    total_cost, by_model = 0.0, {}
    for item in prepared:
        model = item["model"]
        # One UTF-8 byte is at most one token; 16 tokens per message cover the chat template's markers.
        content_bytes = sum(
            len(str(message.get("content", "")).encode("utf-8")) for message in item["messages"]
        )
        input_tokens = content_bytes + TEMPLATE_TOKENS_PER_MESSAGE * len(item["messages"])
        output_tokens = item["max_tokens"]
        estimated = input_tokens + output_tokens
        if model == LOCAL_MODEL:
            prompt_price, completion_price = 0.0, 0.0
        else:
            prompt_price, completion_price = prices[model]
        cost = input_tokens * prompt_price + output_tokens * completion_price
        total_cost += cost
        agg = by_model.setdefault(
            model,
            {
                "calls": 0,
                "tokens": 0,
                "cost": 0.0,
                "prompt": prompt_price,
                "completion": completion_price,
            },
        )
        agg["calls"] += 1
        agg["tokens"] += estimated
        agg["cost"] += cost
        print(f"call {item['id']}: estimated_tokens={estimated} cost_usd={cost:.8f}")
    for model, agg in by_model.items():
        print(
            f"model {model}: calls={agg['calls']} estimated_tokens={agg['tokens']} "
            f"input=${agg['prompt'] * 1_000_000:.4f}/M "
            f"output=${agg['completion'] * 1_000_000:.4f}/M cost_usd={agg['cost']:.8f}"
        )
    summary = (
        f"calls={len(prepared)} total_estimate_usd={total_cost:.8f} "
        f"remaining_usd={budget['remaining']:.6f}"
    )
    if budget["phase"]:
        summary += f" pot={budget['phase']}"
    print(summary)
    return 0


def _batch_remaining(items, settings):
    if not any(item["model"] != LOCAL_MODEL for item in items):
        return "unchanged"
    try:
        base, key = settings if settings is not None else _settings()
        return "{:.6f}".format(_fetch_budget(base, key)["remaining"])
    except (CallFailedError, CallRefusedError, OSError, ValueError):
        return "unknown"


def _print_summary(state, items):
    print(
        f"done={state['done']} skipped={state['skipped']} failed={state['failed']} "
        f"cost_usd={state['cost']:.8f} "
        f"remaining_usd={_batch_remaining(items, state['settings'])} "
        f"unsent={state['unsent']}",
        file=sys.stderr,
    )


def complete(messages, *, model, max_tokens=1024, **params):
    raw = {"messages": messages, "model": model, "max_tokens": max_tokens, **params}
    raw["id"] = "call"
    item = _item(raw, model, max_tokens)
    payload = _payload_for(item)
    result = _send(payload, model, local=(model == LOCAL_MODEL), request_hash=_hash(payload))
    result["id"] = "call"
    return result


def _failed_for_money(state, total_items):
    return (
        state["failed"] > 0
        and state["failed"] == total_items
        and state["money_failed"] == state["failed"]
        and state["done"] == 0
        and state["skipped"] == 0
    )


def complete_many(items, out_path, *, model=None, max_tokens=1024, parallel=8):
    checked = [
        _item(value, model, max_tokens, f"item {index}") for index, value in enumerate(items, 1)
    ]
    ids = [item["id"] for item in checked]
    if len(set(ids)) != len(ids):
        raise ValueError("every item needs a unique id")
    _check_parallel(parallel)
    state = _batch(checked, out_path, parallel)
    if state["refusal"] is not None:
        raise state["refusal"]
    if _failed_for_money(state, len(checked)):
        raise next(iter(state["price_refusals"].values()))
    records, _ = _existing(Path(out_path))
    return {record["id"]: record for record in records}


def _parser():
    parser = argparse.ArgumentParser(
        description="Call the run's model service or its free local model."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    models = sub.add_parser("models", help="List models sorted by price.")
    models.add_argument(
        "words", nargs="*", help="Only models whose id or name contains every word."
    )
    models.add_argument("--limit", type=int, default=20)
    sub.add_parser("budget", help="Show the run's money.")
    ask = sub.add_parser("ask", help="Ask one model one question.")
    ask.add_argument("--model", required=True)
    ask.add_argument("--system", default=None)
    ask.add_argument("--max-tokens", type=int, default=1024)
    ask.add_argument("text")
    batch = sub.add_parser("batch", help="Answer an input JSONL file into an output JSONL file.")
    batch.add_argument("input")
    batch.add_argument("output")
    batch.add_argument("--model", default=None)
    batch.add_argument("--max-tokens", type=int, default=1024)
    batch.add_argument("--parallel", type=int, default=8)
    batch.add_argument("--estimate", action="store_true")
    return parser


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        if args.command == "models":
            for line in _models(args.words, args.limit):
                print(line)
            return 0
        if args.command == "budget":
            _budget()
            return 0
        if args.command == "ask":
            messages = [{"role": "user", "content": args.text}]
            if args.system is not None:
                messages.insert(0, {"role": "system", "content": args.system})
            result = complete(messages, model=args.model, max_tokens=args.max_tokens)
            print(result["text"])
            usage = result["usage"]
            print(
                "tokens prompt={} completion={} cost_usd={}".format(
                    usage.get("prompt_tokens"), usage.get("completion_tokens"), result["cost_usd"]
                ),
                file=sys.stderr,
            )
            return 0
        items = _read_items(args.input, args.model, args.max_tokens)
        _check_parallel(args.parallel)
        if args.estimate:
            return _estimate(items, args.output)
        state = _batch(items, args.output, args.parallel)
        seen = set()
        if state["refusal"] is not None:
            print(state["refusal"].message, file=sys.stderr)
            seen.add(state["refusal"].message)
        for exc in state["price_refusals"].values():
            if exc.message not in seen:
                print(exc.message, file=sys.stderr)
                seen.add(exc.message)
        _print_summary(state, items)
        if state["refusal"] is not None or _failed_for_money(state, len(items)):
            return 3
        return 1 if state["failed"] else 0
    except CallRefusedError as exc:
        print(exc.message, file=sys.stderr)
        return 3
    except (CallFailedError, ValueError, OSError) as exc:
        print(getattr(exc, "message", str(exc)), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
