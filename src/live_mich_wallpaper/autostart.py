from __future__ import annotations

import shlex
from pathlib import Path

from live_mich_wallpaper.constants import (
    APP_NAME,
    AUTOSTART_DELAY_S,
    DAEMON_FLAG,
    ICON_NAME,
    PACKAGE_NAME,
    PYTHON_COMMAND,
)
from live_mich_wallpaper.files import remove_if_exists, write_atomic

DESKTOP_QUOTED_CHARACTERS = ("\\", '"', "`", "$")


class AutostartError(Exception):
    pass


def daemon_shell_command(package_root: Path) -> str:
    return (
        f"sleep {AUTOSTART_DELAY_S} && exec env PYTHONPATH={shlex.quote(str(package_root))} "
        f"{PYTHON_COMMAND} -m {PACKAGE_NAME} {DAEMON_FLAG}"
    )


def escape_desktop_argument(text: str) -> str:
    for character in DESKTOP_QUOTED_CHARACTERS:
        text = text.replace(character, "\\" + character)
    return text.replace("\\", "\\\\").replace("%", "%%")


def autostart_entry(package_root: Path) -> str:
    command = escape_desktop_argument(daemon_shell_command(package_root))
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        f"Name={APP_NAME}\n"
        f"Comment=Wallpaper animado de {APP_NAME}\n"
        f'Exec=sh -c "{command}"\n'
        f"Icon={ICON_NAME}\n"
        "Terminal=false\n"
        "NoDisplay=true\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


class Autostart:
    def __init__(self, desktop_file: Path, package_root: Path) -> None:
        self._desktop_file = desktop_file
        self._package_root = package_root

    def enable(self) -> None:
        try:
            write_atomic(self._desktop_file, autostart_entry(self._package_root))
        except OSError as error:
            raise AutostartError(str(error)) from error

    def disable(self) -> None:
        try:
            remove_if_exists(self._desktop_file)
        except OSError as error:
            raise AutostartError(str(error)) from error
