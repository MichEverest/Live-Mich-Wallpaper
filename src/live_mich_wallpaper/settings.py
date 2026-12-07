from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from live_mich_wallpaper.files import write_atomic


class SettingsSaveError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    limit_fps: bool = True

    def with_limit_fps(self, limit_fps: bool) -> Settings:
        return replace(self, limit_fps=limit_fps)


def load_settings(path: Path) -> Settings:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    if not isinstance(data, dict):
        return Settings()
    limit_fps = data.get("limit_fps")
    if not isinstance(limit_fps, bool):
        return Settings()
    return Settings(limit_fps=limit_fps)


def save_settings(path: Path, settings: Settings) -> None:
    try:
        write_atomic(path, json.dumps(asdict(settings), indent=2) + "\n")
    except OSError as error:
        raise SettingsSaveError(str(error)) from error
