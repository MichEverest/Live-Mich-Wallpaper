from __future__ import annotations

import logging
import os
import signal
import subprocess
from contextlib import suppress
from pathlib import Path

import cairo
from gi.repository import Gdk, GdkX11, GLib, Gtk

from live_mich_wallpaper.constants import (
    APP_ID,
    APP_NAME,
    COVER_CHECK_INTERVAL_MS,
    LOG_DATE_FORMAT,
    LOG_FORMAT,
    MPV_CHECK_INTERVAL_S,
    MPV_COMMAND,
    MPV_FPS_LIMIT_OPTION,
    MPV_OPTIONS,
    MPV_TERMINATE_TIMEOUT_S,
    NEMO_HIDE_DELAY_MS,
    NEMO_RESTORE_DELAY_MS,
    PROGRAM_CLASS,
    AppPaths,
)
from live_mich_wallpaper.daemon_control import DaemonController, MpvNotFoundError, require_mpv
from live_mich_wallpaper.desktop_cover import DesktopCoverWatcher
from live_mich_wallpaper.files import remove_if_exists
from live_mich_wallpaper.library import Library, VideoNotFoundError
from live_mich_wallpaper.mpv_ipc import MpvIpc, MpvIpcError, ipc_server_option
from live_mich_wallpaper.nemo import GSettingsError, NemoDesktopLayout
from live_mich_wallpaper.settings import Settings, load_settings

logger = logging.getLogger(__name__)


class NoActiveWallpaperError(Exception):
    pass


class DisplayUnavailableError(Exception):
    pass


def configure_logging(log_file: Path) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format=LOG_FORMAT,
        datefmt=LOG_DATE_FORMAT,
    )


def require_display() -> Gdk.Display:
    display = Gdk.Display.get_default()
    if display is None:
        raise DisplayUnavailableError("No hay una pantalla X disponible")
    return display


def active_video(library: Library) -> Path:
    wallpaper = library.active
    if wallpaper is None:
        raise NoActiveWallpaperError("No hay ningún wallpaper activo; el daemon no se inicia")
    return library.existing_video_path(wallpaper)


def primary_monitor_geometry(display: Gdk.Display) -> Gdk.Rectangle:
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    return monitor.get_geometry()


def playback_options(settings: Settings, socket_path: Path) -> list[str]:
    options = [ipc_server_option(socket_path)]
    if settings.limit_fps:
        options.append(MPV_FPS_LIMIT_OPTION)
    return options


def mpv_command(xid: int, video: Path, extra_options: list[str]) -> list[str]:
    return [MPV_COMMAND, f"--wid={xid}", *MPV_OPTIONS, *extra_options, "--", str(video)]


def build_desktop_window(geometry: Gdk.Rectangle) -> Gtk.Window:
    window = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    window.set_title(APP_NAME)
    window.set_decorated(False)
    window.set_type_hint(Gdk.WindowTypeHint.DESKTOP)
    window.set_skip_taskbar_hint(True)
    window.set_skip_pager_hint(True)
    window.set_accept_focus(False)
    window.set_focus_on_map(False)
    window.set_default_size(geometry.width, geometry.height)
    window.resize(geometry.width, geometry.height)
    window.move(geometry.x, geometry.y)
    window.stick()
    return window


def make_click_through(window: Gtk.Window) -> int:
    window.realize()
    gdk_window = window.get_window()
    gdk_window.input_shape_combine_region(cairo.Region(), 0, 0)
    return GdkX11.X11Window.get_xid(gdk_window)


class WallpaperDaemon:
    def __init__(
        self,
        video: Path,
        display: Gdk.Display,
        controller: DaemonController,
        nemo_layout: NemoDesktopLayout,
        mpv_options: list[str],
        mpv_ipc: MpvIpc,
    ) -> None:
        self._video = video
        self._display = display
        self._controller = controller
        self._nemo_layout = nemo_layout
        self._mpv_options = mpv_options
        self._mpv_ipc = mpv_ipc
        self._window: Gtk.Window | None = None
        self._cover_watcher: DesktopCoverWatcher | None = None
        self._mpv: subprocess.Popen[bytes] | None = None
        self._paused = False
        self._closing = False

    def run(self) -> int:
        self._become_session_leader()
        self._controller.stop(exclude=os.getpid())
        self._controller.write_pid(os.getpid())
        self._install_signal_handlers()
        xid = self._show_window()
        try:
            self._mpv = self._launch_mpv(xid)
        except OSError as error:
            logger.error("No se pudo iniciar mpv: %s", error)
            self._controller.clear_pid(os.getpid())
            return 1
        logger.info("Reproduciendo %s (pid %s, mpv %s)", self._video, os.getpid(), self._mpv.pid)
        GLib.timeout_add_seconds(MPV_CHECK_INTERVAL_S, self._check_mpv)
        GLib.timeout_add(NEMO_HIDE_DELAY_MS, self._hide_nemo_desktop)
        GLib.timeout_add(COVER_CHECK_INTERVAL_MS, self._sync_pause_with_cover)
        Gtk.main()
        return 0

    def _become_session_leader(self) -> None:
        with suppress(OSError):
            os.setsid()

    def _install_signal_handlers(self) -> None:
        for signal_number in (signal.SIGTERM, signal.SIGINT):
            GLib.unix_signal_add(
                GLib.PRIORITY_HIGH, signal_number, self._on_signal, signal_number.name
            )

    def _show_window(self) -> int:
        geometry = primary_monitor_geometry(self._display)
        window = build_desktop_window(geometry)
        xid = make_click_through(window)
        window.show()
        self._window = window
        self._cover_watcher = DesktopCoverWatcher(geometry)
        return xid

    def _launch_mpv(self, xid: int) -> subprocess.Popen[bytes]:
        command = mpv_command(xid, self._video, self._mpv_options)
        return subprocess.Popen(command, stdin=subprocess.DEVNULL)

    def _sync_pause_with_cover(self) -> bool:
        if self._closing or self._cover_watcher is None:
            return False
        covered = self._cover_watcher.is_covered()
        if covered == self._paused:
            return True
        try:
            self._mpv_ipc.set_pause(covered)
        except MpvIpcError as error:
            logger.debug("mpv todavía no acepta órdenes: %s", error)
            return True
        self._paused = covered
        logger.info(
            "Escritorio tapado: video en pausa"
            if covered
            else "Escritorio visible: video en marcha"
        )
        return True

    def _hide_nemo_desktop(self) -> bool:
        if self._closing:
            return False
        try:
            hidden = self._nemo_layout.hide()
        except GSettingsError as error:
            logger.warning("No se pudo ocultar el escritorio de Nemo: %s", error)
            return False
        if hidden:
            GLib.timeout_add(NEMO_RESTORE_DELAY_MS, self._restore_nemo_desktop)
        return False

    def _restore_nemo_desktop(self) -> bool:
        try:
            self._nemo_layout.restore()
        except GSettingsError as error:
            logger.warning("No se pudo restaurar el escritorio de Nemo: %s", error)
        return False

    def _check_mpv(self) -> bool:
        if self._closing or self._mpv is None:
            return False
        code = self._mpv.poll()
        if code is None:
            return True
        self._shutdown(f"mpv terminó por su cuenta (código {code})")
        return False

    def _on_signal(self, signal_name: str) -> bool:
        self._shutdown(f"Recibida señal {signal_name}")
        return False

    def _stop_mpv(self) -> None:
        if self._mpv is None or self._mpv.poll() is not None:
            return
        self._mpv.terminate()
        try:
            self._mpv.wait(timeout=MPV_TERMINATE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            self._mpv.kill()
            self._mpv.wait()

    def _shutdown(self, reason: str) -> None:
        if self._closing:
            return
        self._closing = True
        logger.info("Cerrando: %s", reason)
        self._stop_mpv()
        self._restore_nemo_desktop()
        self._controller.clear_pid(os.getpid())
        Gtk.main_quit()


def run_daemon(paths: AppPaths, package_root: Path) -> int:
    GLib.set_prgname(APP_ID)
    Gdk.set_program_class(PROGRAM_CLASS)
    configure_logging(paths.log_file)
    library = Library.load(paths.library_file, paths.videos_dir)
    try:
        video = active_video(library)
        require_mpv()
        display = require_display()
    except NoActiveWallpaperError as reason:
        logger.info("%s", reason)
        return 0
    except (VideoNotFoundError, MpvNotFoundError, DisplayUnavailableError) as error:
        logger.error("%s", error)
        return 1
    controller = DaemonController(paths, package_root)
    options = playback_options(load_settings(paths.settings_file), paths.mpv_socket)
    daemon = WallpaperDaemon(
        video, display, controller, NemoDesktopLayout(), options, MpvIpc(paths.mpv_socket)
    )
    try:
        return daemon.run()
    finally:
        remove_if_exists(paths.mpv_socket)
