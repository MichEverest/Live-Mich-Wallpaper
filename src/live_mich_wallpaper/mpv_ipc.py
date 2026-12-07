from __future__ import annotations

import json
import socket
from pathlib import Path

from live_mich_wallpaper.constants import MPV_IPC_TIMEOUT_S


class MpvIpcError(Exception):
    pass


def ipc_server_option(socket_path: Path) -> str:
    return f"--input-ipc-server={socket_path}"


class MpvIpc:
    def __init__(self, socket_path: Path) -> None:
        self._socket_path = socket_path

    def set_pause(self, paused: bool) -> None:
        self._send(["set_property", "pause", paused])

    def _send(self, command: list[object]) -> None:
        message = json.dumps({"command": command}).encode() + b"\n"
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
                connection.settimeout(MPV_IPC_TIMEOUT_S)
                connection.connect(str(self._socket_path))
                connection.sendall(message)
                reply = connection.recv(4096)
        except OSError as error:
            raise MpvIpcError(str(error)) from error
        status = command_status(reply)
        if status != "success":
            raise MpvIpcError(status)


def command_status(reply: bytes) -> str:
    for line in reply.splitlines():
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if isinstance(data, dict) and "error" in data:
            return str(data["error"])
    return "sin respuesta de mpv"
