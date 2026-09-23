"""Live-server integration script (not a pytest test).

Run manually while the backend is up:
    python3 tests/api_quick_check.py
"""

import asyncio

BASE_URL = "http://127.0.0.1:17400"


async def main() -> int:
    try:
        import httpx
    except ImportError:
        print("[SKIP] httpx is not installed")
        return 0

    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            response = await client.get(f"{BASE_URL}/api/health")
            print(f"[INFO] GET /api/health -> {response.status_code} {response.text[:120]}")
            llm = await client.get(f"{BASE_URL}/api/health/llm")
            print(f"[INFO] GET /api/health/llm -> {llm.status_code} {llm.text[:200]}")
        except Exception as exc:
            print(f"[ERROR] backend is not reachable at {BASE_URL}: {exc}")
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
