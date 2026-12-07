from __future__ import annotations

import subprocess

from live_mich_wallpaper.constants import (
    GSETTINGS_TIMEOUT_S,
    NEMO_HIDDEN_LAYOUT,
    NEMO_LAYOUT_KEY,
    NEMO_SCHEMA,
)


class GSettingsError(Exception):
    pass


def _run_gsettings(*arguments: str) -> str:
    try:
        result = subprocess.run(
            ["gsettings", *arguments],
            capture_output=True,
            text=True,
            timeout=GSETTINGS_TIMEOUT_S,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise GSettingsError(str(error)) from error
    if result.returncode != 0:
        raise GSettingsError(result.stderr.strip() or f"gsettings terminó con {result.returncode}")
    return result.stdout.strip()


def read_desktop_layout() -> str:
    value = _run_gsettings("get", NEMO_SCHEMA, NEMO_LAYOUT_KEY)
    if not value:
        raise GSettingsError(f"{NEMO_SCHEMA} {NEMO_LAYOUT_KEY} está vacío")
    return value


def write_desktop_layout(value: str) -> None:
    _run_gsettings("set", NEMO_SCHEMA, NEMO_LAYOUT_KEY, value)


class NemoDesktopLayout:
    def __init__(self) -> None:
        self._original: str | None = None

    def hide(self) -> bool:
        original = read_desktop_layout()
        if original == NEMO_HIDDEN_LAYOUT:
            return False
        self._original = original
        write_desktop_layout(NEMO_HIDDEN_LAYOUT)
        return True

    def restore(self) -> None:
        if self._original is None:
            return
        original = self._original
        self._original = None
        write_desktop_layout(original)
