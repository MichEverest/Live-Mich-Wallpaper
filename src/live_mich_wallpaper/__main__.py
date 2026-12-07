from __future__ import annotations

import sys

from live_mich_wallpaper.constants import DAEMON_FLAG, PACKAGE_ROOT, AppPaths
from live_mich_wallpaper.ui import run_gui
from live_mich_wallpaper.wallpaper_window import run_daemon


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    paths = AppPaths.default()
    if arguments[:1] == [DAEMON_FLAG]:
        return run_daemon(paths, PACKAGE_ROOT)
    return run_gui(paths, PACKAGE_ROOT)


if __name__ == "__main__":
    sys.exit(main())
