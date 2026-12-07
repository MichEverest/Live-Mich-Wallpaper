from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Live Mich Wallpaper"
APP_ID = "live-mich-wallpaper"
PROGRAM_CLASS = "Live-mich-wallpaper"
PACKAGE_NAME = "live_mich_wallpaper"
PACKAGE_ROOT = Path(__file__).resolve().parent.parent
ICON_NAME = APP_ID
ICON_FILE = (
    Path(__file__).resolve().parent
    / "assets"
    / "icons"
    / "hicolor"
    / "512x512"
    / "apps"
    / f"{APP_ID}.png"
)
DAEMON_FLAG = "--daemon"
PYTHON_COMMAND = "python3"
MPV_COMMAND = "mpv"

NEMO_SCHEMA = "org.nemo.desktop"
NEMO_LAYOUT_KEY = "desktop-layout"
NEMO_HIDDEN_LAYOUT = "'false::false'"

NEMO_HIDE_DELAY_MS = 1500
NEMO_RESTORE_DELAY_MS = 1200
MPV_CHECK_INTERVAL_S = 2
MPV_TERMINATE_TIMEOUT_S = 3
DAEMON_STOP_TIMEOUT_S = 5
DAEMON_POLL_INTERVAL_S = 0.1
DAEMON_KILL_GRACE_S = 0.2
DAEMON_START_CHECK_MS = 2500
AUTOSTART_DELAY_S = 4
GSETTINGS_TIMEOUT_S = 5
COVER_CHECK_INTERVAL_MS = 1000
MPV_IPC_TIMEOUT_S = 1

FPS_LIMIT = 30
MPV_FPS_LIMIT_OPTION = f"--vf=fps={FPS_LIMIT}"

WALLPAPER_ID_LENGTH = 12
LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

MPV_OPTIONS = (
    "--loop-file=inf",
    "--no-audio",
    "--no-osc",
    "--osd-level=0",
    "--no-input-default-bindings",
    "--input-vo-keyboard=no",
    "--input-cursor=no",
    "--no-terminal",
    "--really-quiet",
    "--no-config",
    "--hwdec=auto-safe",
    "--panscan=1.0",
    "--keepaspect=yes",
    "--no-resume-playback",
    "--idle=no",
    "--profile=fast",
)


def _xdg_dir(variable: str, fallback: Path) -> Path:
    value = os.environ.get(variable, "")
    return Path(value) if value else fallback


@dataclass(frozen=True)
class AppPaths:
    data_dir: Path
    autostart_file: Path

    @classmethod
    def default(cls) -> AppPaths:
        home = Path.home()
        data_home = _xdg_dir("XDG_DATA_HOME", home / ".local" / "share")
        config_home = _xdg_dir("XDG_CONFIG_HOME", home / ".config")
        return cls(
            data_dir=data_home / APP_ID,
            autostart_file=config_home / "autostart" / f"{APP_ID}.desktop",
        )

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def library_file(self) -> Path:
        return self.data_dir / "library.json"

    @property
    def pid_file(self) -> Path:
        return self.data_dir / "daemon.pid"

    @property
    def log_file(self) -> Path:
        return self.data_dir / "daemon.log"

    @property
    def settings_file(self) -> Path:
        return self.data_dir / "settings.json"

    @property
    def mpv_socket(self) -> Path:
        return self.data_dir / "mpv.sock"
