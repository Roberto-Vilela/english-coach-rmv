"""Single-user local SIWC connection. Never return credentials to the browser."""
import asyncio
import base64
import hashlib
import json
import logging
import os
import secrets
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode

import httpx

from ..core.config import settings

AUTH = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
REDIRECT = "http://127.0.0.1:17400/api/llm/chatgpt/callback"
SCOPE = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
_pending: dict = {}
_lock = threading.Lock()


@asynccontextmanager
async def _serialized():
    # Writing runs through asyncio.run on a worker thread; voice uses the main
    # event loop. A process lock avoids binding auth state to either loop.
    while not _lock.acquire(blocking=False):
        await asyncio.sleep(0.05)
    try:
        yield
    finally:
        _lock.release()


class _CallbackLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) >= 3:
            args = list(record.args)
            if isinstance(args[2], str) and args[2].startswith("/api/llm/chatgpt/callback?"):
                args[2] = "/api/llm/chatgpt/callback?[redacted]"
                record.args = tuple(args)
        return True


logging.getLogger("uvicorn.access").addFilter(_CallbackLogFilter())


def _path() -> Path:
    return Path(settings.session_db_path).parent / "chatgpt_connection.json"


def _read() -> dict:
    try:
        return json.loads(_path().read_text())
    except FileNotFoundError:
        return {}


def _write(data: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(8))
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w") as stream:
            json.dump(data, stream)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def status() -> dict:
    data = _read()
    return {"connected": bool(data.get("refresh_token") or data.get("access_token")),
            "email": data.get("email", ""),
            "plan_enabled": "chatgpt.tokens.use.direct" in data.get("scope", "").split()}


def _start() -> str:
    data = _read()
    host = data.get("ext_agent_host_id") or "urn:uuid:" + str(uuid.uuid4())
    data["ext_agent_host_id"] = host
    _write(data)
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    _pending.clear()
    registered = data.get("client_id", "dynamic_agent_client")
    _pending.update(state=state, nonce=nonce, verifier=verifier, expires=time.monotonic() + 600,
                    client_id=registered, subject=data.get("subject"))
    params = dict(client_id=registered,
                  ext_agent_host_id=host, response_type="code", redirect_uri=REDIRECT,
                  scope=SCOPE, resource=RESOURCE, state=state, nonce=nonce,
                  code_challenge_method="S256",
                  code_challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("="))
    if registered == "dynamic_agent_client":
        params["agent_name_hint"] = "English Coach - RMV"
    elif data.get("id_token"):
        params["id_token_hint"] = data["id_token"]
    return AUTH + "/api/accounts/authorize?" + urlencode(params)


async def start() -> str:
    async with _serialized():
        # Fail before opening a browser when the JWT verification dependency is absent.
        try:
            import jwt  # noqa: F401
        except ImportError as exc:
            raise ValueError("Install backend/requirements.txt before connecting ChatGPT.") from exc
        return _start()


async def finish(state: str, code: str = "", client_id: str = "", error: str = "") -> None:
    async with _serialized():
        if (not _pending or time.monotonic() > _pending["expires"]
                or not secrets.compare_digest(state, _pending["state"])):
            raise ValueError("Invalid or expired sign-in attempt. Start again in Settings.")
        pending = dict(_pending)
        _pending.clear()
        if error:
            raise ValueError("ChatGPT sign-in was declined. Your previous connection was kept.")
        registered = pending["client_id"]
        if registered != "dynamic_agent_client":
            if client_id and client_id != registered:
                raise ValueError("ChatGPT returned a different client registration.")
            client_id = registered
        if not code or not client_id or client_id == "dynamic_agent_client":
            raise ValueError("ChatGPT registration did not return a code and issued client ID.")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(AUTH + "/api/accounts/oauth/token", data={
                "grant_type": "authorization_code", "client_id": client_id, "code": code,
                "code_verifier": pending["verifier"], "redirect_uri": REDIRECT, "resource": RESOURCE,
            })
            response.raise_for_status()
            tokens = response.json()
            discovery = await client.get(AUTH + "/.well-known/openid-configuration")
            discovery.raise_for_status()
            metadata = discovery.json()
            jwks_url = metadata["jwks_uri"]
            if not jwks_url.startswith(AUTH + "/") or metadata["issuer"] != AUTH:
                raise ValueError("Unexpected OpenAI identity metadata.")
            keys = await client.get(jwks_url)
            keys.raise_for_status()
        import jwt
        encoded = tokens["id_token"]
        header = jwt.get_unverified_header(encoded)
        key_data = next(key for key in keys.json()["keys"] if key.get("kid") == header.get("kid"))
        key = jwt.PyJWK.from_dict(key_data)
        claims = jwt.decode(encoded, key.key, algorithms=["RS256"], audience=client_id, issuer=AUTH,
                            options={"require": ["exp", "iat", "sub", "nonce"]})
        if pending.get("subject") and claims["sub"] != pending["subject"]:
            raise ValueError("ChatGPT returned a different account. Disconnect first to switch accounts.")
        if not secrets.compare_digest(claims["nonce"], pending["nonce"]):
            raise ValueError("ChatGPT identity nonce mismatch.")
        if "chatgpt.tokens.use.direct" not in tokens.get("scope", "").split():
            raise ValueError("ChatGPT plan usage was not authorized. Enable it during sign-in.")
        if not tokens.get("access_token"):
            raise ValueError("ChatGPT did not issue an access token.")
        _write({**tokens, "client_id": client_id, "subject": claims["sub"],
                "email": claims.get("email", ""), "ext_agent_host_id": _read()["ext_agent_host_id"],
                "expires_at": time.time() + tokens.get("expires_in", 3600)})


async def access_token() -> str:
    async with _serialized():
        data = _read()
        if "chatgpt.tokens.use.direct" not in data.get("scope", "").split():
            raise ValueError("Connect an eligible ChatGPT account in Settings.")
        if data.get("expires_at", 0) > time.time() + 60 and data.get("access_token"):
            return data["access_token"]
        if not data.get("refresh_token"):
            raise ValueError("ChatGPT connection expired. Sign in again in Settings.")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(AUTH + "/api/accounts/oauth/token", data={
                "grant_type": "refresh_token", "client_id": data["client_id"],
                "refresh_token": data["refresh_token"], "resource": RESOURCE,
            })
            response.raise_for_status()
            fresh = response.json()
        updated = {**data, **fresh, "expires_at": time.time() + fresh.get("expires_in", 3600)}
        if "chatgpt.tokens.use.direct" not in updated.get("scope", "").split():
            raise ValueError("ChatGPT plan permission was removed. Sign in again.")
        _write(updated)
        return updated["access_token"]


async def disconnect() -> None:
    async with _serialized():
        data = _read()
        _pending.clear()
        _write({"ext_agent_host_id": data.get("ext_agent_host_id") or "urn:uuid:" + str(uuid.uuid4())})
