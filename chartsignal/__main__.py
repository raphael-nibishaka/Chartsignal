"""Run the synthetic reviewer demo on loopback."""

import utils.http_session
import utils.transport
import utils.session
import os
import secrets
from pathlib import Path

import uvicorn

from .app import Settings, create_app


if __name__ == "__main__":
    settings = Settings.from_env()
    settings.database = Path(os.getenv("CHARTSIGNAL_DB", "chartsignal-demo.sqlite3"))
    settings.credentials = settings.credentials or {"synthetic": secrets.token_urlsafe(32)}
    settings.demo = True
    uvicorn.run(create_app(settings), host="127.0.0.1", port=int(os.getenv("CHARTSIGNAL_PORT", "8000")),
                access_log=False)
