from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from live_mich_wallpaper.constants import WALLPAPER_ID_LENGTH
from live_mich_wallpaper.files import remove_if_exists, write_atomic


class LibraryError(Exception):
    pass


class WallpaperNotFoundError(LibraryError):
    pass


class VideoNotFoundError(LibraryError):
    pass


class VideoImportError(LibraryError):
    pass


class LibrarySaveError(LibraryError):
    pass


@dataclass(frozen=True)
class Wallpaper:
    id: str
    name: str
    description: str
    file: str

    @property
    def display_name(self) -> str:
        return self.name or self.file

    @classmethod
    def from_dict(cls, data: Any) -> Wallpaper | None:
        if not isinstance(data, dict):
            return None
        if not data.get("id") or not data.get("file"):
            return None
        return cls(
            id=str(data["id"]),
            name=str(data.get("name") or ""),
            description=str(data.get("description") or ""),
            file=str(data["file"]),
        )


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _parse_wallpapers(raw_items: Any) -> list[Wallpaper]:
    if not isinstance(raw_items, list):
        return []
    parsed = (Wallpaper.from_dict(item) for item in raw_items)
    return [wallpaper for wallpaper in parsed if wallpaper is not None]


class Library:
    def __init__(
        self,
        library_file: Path,
        videos_dir: Path,
        wallpapers: list[Wallpaper] | None = None,
        active_id: str | None = None,
    ) -> None:
        self._library_file = library_file
        self._videos_dir = videos_dir
        self._wallpapers = list(wallpapers or [])
        self._active_id = active_id if self._contains(active_id) else None

    @classmethod
    def load(cls, library_file: Path, videos_dir: Path) -> Library:
        data = _read_json(library_file)
        wallpapers = _parse_wallpapers(data.get("items"))
        active_id = data.get("active")
        return cls(library_file, videos_dir, wallpapers, active_id)

    @property
    def wallpapers(self) -> tuple[Wallpaper, ...]:
        return tuple(self._wallpapers)

    @property
    def active_id(self) -> str | None:
        return self._active_id

    @property
    def active(self) -> Wallpaper | None:
        if self._active_id is None:
            return None
        return self.get(self._active_id)

    def get(self, wallpaper_id: str) -> Wallpaper:
        for wallpaper in self._wallpapers:
            if wallpaper.id == wallpaper_id:
                return wallpaper
        raise WallpaperNotFoundError(f"No existe el wallpaper {wallpaper_id}")

    def video_path(self, wallpaper: Wallpaper) -> Path:
        return self._videos_dir / Path(wallpaper.file).name

    def existing_video_path(self, wallpaper: Wallpaper) -> Path:
        path = self.video_path(wallpaper)
        if not path.is_file():
            raise VideoNotFoundError(f"No se encuentra el video {path}")
        return path

    def add(self, source: Path, name: str, description: str = "") -> Wallpaper:
        wallpaper_id = uuid.uuid4().hex[:WALLPAPER_ID_LENGTH]
        wallpaper = Wallpaper(wallpaper_id, name, description, f"{wallpaper_id}_{source.name}")
        self._copy_video(source, self.video_path(wallpaper))
        self._wallpapers.append(wallpaper)
        return wallpaper

    def remove(self, wallpaper_id: str) -> Wallpaper:
        wallpaper = self.get(wallpaper_id)
        self._wallpapers.remove(wallpaper)
        if self._active_id == wallpaper_id:
            self._active_id = None
        return wallpaper

    def discard_video(self, wallpaper: Wallpaper) -> None:
        remove_if_exists(self.video_path(wallpaper))

    def activate(self, wallpaper_id: str) -> Wallpaper:
        wallpaper = self.get(wallpaper_id)
        self._active_id = wallpaper_id
        return wallpaper

    def deactivate(self) -> None:
        self._active_id = None

    def save(self) -> None:
        data = {
            "items": [asdict(wallpaper) for wallpaper in self._wallpapers],
            "active": self._active_id,
        }
        try:
            write_atomic(self._library_file, json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        except OSError as error:
            raise LibrarySaveError(str(error)) from error

    def _contains(self, wallpaper_id: str | None) -> bool:
        return any(wallpaper.id == wallpaper_id for wallpaper in self._wallpapers)

    def _copy_video(self, source: Path, destination: Path) -> None:
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        except OSError as error:
            remove_if_exists(destination)
            raise VideoImportError(str(error)) from error
