import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    source_repo: str


def get_settings() -> Settings:
    return Settings(
        source_repo=os.environ['SOURCE_REPO'],
    )
