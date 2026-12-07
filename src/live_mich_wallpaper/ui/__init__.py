from __future__ import annotations

from contextlib import suppress
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from live_mich_wallpaper.autostart import Autostart
from live_mich_wallpaper.constants import APP_ID, ICON_FILE, PROGRAM_CLASS, AppPaths
from live_mich_wallpaper.daemon_control import DaemonController
from live_mich_wallpaper.ui.main_window import MainWindow


def run_gui(paths: AppPaths, package_root: Path) -> int:
    GLib.set_prgname(APP_ID)
    Gdk.set_program_class(PROGRAM_CLASS)
    with suppress(GLib.Error):
        Gtk.Window.set_default_icon_from_file(str(ICON_FILE))
    daemon = DaemonController(paths, package_root)
    autostart = Autostart(paths.autostart_file, package_root)
    window = MainWindow(paths, daemon, autostart)
    window.show_all()
    Gtk.main()
    return 0
