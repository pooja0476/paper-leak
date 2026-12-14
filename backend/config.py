import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("PAPER_LEAK_SECRET_KEY", "dev-only-change-this-before-deployment")
    SQLALCHEMY_DATABASE_URI = (
        f"sqlite:///{(BASE_DIR / 'instance' / 'paper_leak_sentinel.db').as_posix()}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
