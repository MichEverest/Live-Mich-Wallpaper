from __future__ import annotations

import os
import shutil
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

from live_mich_wallpaper.constants import (
    DAEMON_FLAG,
    DAEMON_KILL_GRACE_S,
    DAEMON_POLL_INTERVAL_S,
    DAEMON_STOP_TIMEOUT_S,
    MPV_COMMAND,
    PACKAGE_NAME,
    AppPaths,
)
from live_mich_wallpaper.files import remove_if_exists, write_atomic


class DaemonError(Exception):
    pass


class MpvNotFoundError(DaemonError):
    pass


class DaemonStartError(DaemonError):
    pass


def require_mpv() -> str:
    path = shutil.which(MPV_COMMAND)
    if path is None:
        raise MpvNotFoundError("mpv no está instalado")
    return path


def process_arguments(pid: int) -> list[str]:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return []
    return [argument.decode(errors="replace") for argument in raw.split(b"\0") if argument]


def is_daemon_process(pid: int) -> bool:
    arguments = process_arguments(pid)
    return DAEMON_FLAG in arguments and any(PACKAGE_NAME in argument for argument in arguments)


def reap(pid: int) -> None:
    with suppress(OSError):
        os.waitpid(pid, os.WNOHANG)


def wait_for_exit(pid: int, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        reap(pid)
        if not is_daemon_process(pid):
            return True
        time.sleep(DAEMON_POLL_INTERVAL_S)
    return False


def kill_forcefully(pid: int) -> None:
    with suppress(ProcessLookupError):
        if os.getpgid(pid) == pid:
            os.killpg(pid, signal.SIGKILL)
        else:
            os.kill(pid, signal.SIGKILL)
    time.sleep(DAEMON_KILL_GRACE_S)
    reap(pid)


def terminate_daemon(pid: int) -> None:
    with suppress(ProcessLookupError):
        os.kill(pid, signal.SIGTERM)
    if wait_for_exit(pid, DAEMON_STOP_TIMEOUT_S):
        return
    kill_forcefully(pid)


class DaemonController:
    def __init__(self, paths: AppPaths, package_root: Path) -> None:
        self._paths = paths
        self._package_root = package_root

    def read_pid(self) -> int | None:
        try:
            return int(self._paths.pid_file.read_text(encoding="utf-8").strip())
        except (OSError, ValueError):
            return None

    def write_pid(self, pid: int) -> None:
        write_atomic(self._paths.pid_file, f"{pid}\n")

    def clear_pid(self, pid: int) -> None:
        if self.read_pid() == pid:
            remove_if_exists(self._paths.pid_file)

    def is_running(self) -> bool:
        pid = self.read_pid()
        return pid is not None and is_daemon_process(pid)

    def stop(self, exclude: int | None = None) -> None:
        pid = self.read_pid()
        if pid is None or pid == exclude:
            return
        if is_daemon_process(pid):
            terminate_daemon(pid)
        self.clear_pid(pid)

    def start(self) -> int:
        self.stop()
        try:
            pid = self._spawn()
            self.write_pid(pid)
        except OSError as error:
            raise DaemonStartError(str(error)) from error
        return pid

    def _spawn(self) -> int:
        self._paths.data_dir.mkdir(parents=True, exist_ok=True)
        self._paths.log_file.write_text("", encoding="utf-8")
        environment = {**os.environ, "PYTHONPATH": str(self._package_root)}
        with self._paths.log_file.open("a", encoding="utf-8") as log_file:
            process = subprocess.Popen(
                [sys.executable, "-m", PACKAGE_NAME, DAEMON_FLAG],
                stdin=subprocess.DEVNULL,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                env=environment,
                start_new_session=True,
                close_fds=True,
            )
        return process.pid
