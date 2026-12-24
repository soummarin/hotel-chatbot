"""FastAPI ASGI entrypoint preserving backward-compatible `uvicorn api:app` invocation."""

from __future__ import annotations

import logging
import os

from backend.app import create_app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = create_app()

if __name__ == "__main__":
    import uvicorn

    reload_enabled = os.getenv("UVICORN_RELOAD", "false").lower() == "true"
    uvicorn.run("api:app", host="0.0.0.0", port=8000, reload=reload_enabled)
