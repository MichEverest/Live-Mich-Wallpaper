from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager

from gi.repository import Gdk, GLib, Gtk, Pango

from live_mich_wallpaper.autostart import Autostart, AutostartError
from live_mich_wallpaper.constants import (
    APP_NAME,
    DAEMON_START_CHECK_MS,
    FPS_LIMIT,
    AppPaths,
)
from live_mich_wallpaper.daemon_control import (
    DaemonController,
    DaemonStartError,
    MpvNotFoundError,
    is_daemon_process,
    reap,
    require_mpv,
)
from live_mich_wallpaper.library import (
    Library,
    LibrarySaveError,
    VideoNotFoundError,
    Wallpaper,
    WallpaperNotFoundError,
)
from live_mich_wallpaper.settings import SettingsSaveError, load_settings, save_settings
from live_mich_wallpaper.ui.add_dialog import AddVideoDialog, VideoSubmission
from live_mich_wallpaper.ui.dialogs import confirm, show_error, show_error_detail

WINDOW_WIDTH = 640
WINDOW_HEIGHT = 460
LAYOUT_SPACING = 12
LAYOUT_MARGIN = 12
BUTTON_SPACING = 6
ROW_SPACING = 12
ROW_MARGIN = 10
PLACEHOLDER_MARGIN = 24
ACTIVE_MARK = "● Activo"
EMPTY_LIST_TEXT = (
    "Todavía no hay wallpapers guardados.\nPulsa «Añadir video» para agregar el primero."
)
MPV_MISSING_TEXT = (
    "Live Mich Wallpaper necesita mpv para reproducir los videos.\n"
    "Instálalo con:\n\n<tt>sudo apt install mpv</tt>"
)
FPS_SWITCH_LABEL = f"Limitar a {FPS_LIMIT} fps (menos calor)"
FPS_SWITCH_TOOLTIP = (
    f"Activado: el video se reproduce a {FPS_LIMIT} fps y la tarjeta gráfica se calienta menos.\n"
    "Desactivado: se reproduce a los fps originales del video (por ejemplo 60)."
)
DELETE_DETAIL = "Se borrará el registro y la copia del video. Esta acción no se puede deshacer."


def build_placeholder() -> Gtk.Label:
    placeholder = Gtk.Label(
        label=EMPTY_LIST_TEXT, justify=Gtk.Justification.CENTER, margin=PLACEHOLDER_MARGIN
    )
    placeholder.get_style_context().add_class("dim-label")
    placeholder.show()
    return placeholder


def build_wallpaper_row(wallpaper: Wallpaper, is_active: bool) -> Gtk.ListBoxRow:
    text_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    name_label = Gtk.Label(xalign=0)
    name_label.set_markup(f"<b>{GLib.markup_escape_text(wallpaper.display_name)}</b>")
    name_label.set_ellipsize(Pango.EllipsizeMode.END)
    text_box.pack_start(name_label, False, False, 0)
    if wallpaper.description:
        description_label = Gtk.Label(label=wallpaper.description, xalign=0)
        description_label.set_line_wrap(True)
        description_label.get_style_context().add_class("dim-label")
        text_box.pack_start(description_label, False, False, 0)

    row_box = Gtk.Box(
        orientation=Gtk.Orientation.HORIZONTAL, spacing=ROW_SPACING, margin=ROW_MARGIN
    )
    row_box.pack_start(text_box, True, True, 0)
    if is_active:
        row_box.pack_end(Gtk.Label(label=ACTIVE_MARK), False, False, 0)
    row = Gtk.ListBoxRow()
    row.add(row_box)
    return row


def status_text(library: Library) -> str:
    active = library.active
    if active is None:
        return "Ningún wallpaper activo"
    return f"Wallpaper activo: {active.display_name}"


class MainWindow(Gtk.Window):
    def __init__(self, paths: AppPaths, daemon: DaemonController, autostart: Autostart) -> None:
        super().__init__(title=APP_NAME)
        self._paths = paths
        self._daemon = daemon
        self._autostart = autostart
        self._library = self._load_library()
        self.set_default_size(WINDOW_WIDTH, WINDOW_HEIGHT)
        self.connect("destroy", Gtk.main_quit)

        self._status_label = Gtk.Label(xalign=0)
        self._listbox = self._build_listbox()
        self._add_button = self._build_button("Añadir video", self._on_add)
        self._apply_button = self._build_button("Aplicar", self._on_apply, "suggested-action")
        self._delete_button = self._build_button("Eliminar", self._on_delete, "destructive-action")
        self._deactivate_button = self._build_button("Desactivar", self._on_deactivate)
        self._fps_switch = self._build_fps_switch()
        self.add(self._build_layout())
        self._refresh()

    def _load_library(self) -> Library:
        return Library.load(self._paths.library_file, self._paths.videos_dir)

    def _build_listbox(self) -> Gtk.ListBox:
        listbox = Gtk.ListBox()
        listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        listbox.set_placeholder(build_placeholder())
        listbox.connect("row-selected", lambda *_: self._update_buttons())
        return listbox

    def _build_button(
        self, label: str, handler: Callable[[Gtk.Button], None], style: str | None = None
    ) -> Gtk.Button:
        button = Gtk.Button(label=label)
        button.connect("clicked", handler)
        if style:
            button.get_style_context().add_class(style)
        return button

    def _build_fps_switch(self) -> Gtk.Switch:
        switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        switch.set_active(load_settings(self._paths.settings_file).limit_fps)
        switch.set_tooltip_text(FPS_SWITCH_TOOLTIP)
        switch.connect("notify::active", self._on_fps_switch_changed)
        return switch

    def _build_fps_row(self) -> Gtk.Box:
        label = Gtk.Label(label=FPS_SWITCH_LABEL, xalign=0)
        label.set_tooltip_text(FPS_SWITCH_TOOLTIP)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=BUTTON_SPACING)
        row.pack_start(label, False, False, 0)
        row.pack_end(self._fps_switch, False, False, 0)
        return row

    def _build_layout(self) -> Gtk.Box:
        scrolled = Gtk.ScrolledWindow(vexpand=True)
        scrolled.set_shadow_type(Gtk.ShadowType.IN)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scrolled.add(self._listbox)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=BUTTON_SPACING)
        for button in (self._add_button, self._apply_button, self._delete_button):
            buttons.pack_start(button, False, False, 0)
        buttons.pack_end(self._deactivate_button, False, False, 0)

        layout = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=LAYOUT_SPACING, margin=LAYOUT_MARGIN
        )
        layout.pack_start(self._status_label, False, False, 0)
        layout.pack_start(scrolled, True, True, 0)
        layout.pack_start(self._build_fps_row(), False, False, 0)
        layout.pack_start(buttons, False, False, 0)
        return layout

    def _selected_id(self) -> str | None:
        row = self._listbox.get_selected_row()
        if row is None:
            return None
        wallpapers = self._library.wallpapers
        index = row.get_index()
        if not 0 <= index < len(wallpapers):
            return None
        return wallpapers[index].id

    def _refresh(self, select_id: str | None = None) -> None:
        select_id = select_id or self._selected_id()
        self._library = self._load_library()
        for child in self._listbox.get_children():
            self._listbox.remove(child)
        selected_row = None
        for wallpaper in self._library.wallpapers:
            row = build_wallpaper_row(wallpaper, wallpaper.id == self._library.active_id)
            self._listbox.add(row)
            if wallpaper.id == select_id:
                selected_row = row
        self._listbox.show_all()
        if selected_row is not None:
            self._listbox.select_row(selected_row)
        self._status_label.set_text(status_text(self._library))
        self._update_buttons()

    def _update_buttons(self) -> None:
        has_selection = self._listbox.get_selected_row() is not None
        has_active = self._library.active_id is not None or self._daemon.is_running()
        self._apply_button.set_sensitive(has_selection)
        self._delete_button.set_sensitive(has_selection)
        self._deactivate_button.set_sensitive(has_active)

    @contextmanager
    def _busy_cursor(self) -> Iterator[None]:
        window = self.get_window()
        window.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), "wait"))
        while Gtk.events_pending():
            Gtk.main_iteration()
        try:
            yield
        finally:
            window.set_cursor(None)

    def _import_video(self, submission: VideoSubmission) -> Wallpaper:
        with self._busy_cursor():
            library = self._load_library()
            wallpaper = library.add(submission.source, submission.name, submission.description)
        library.save()
        return wallpaper

    def _activate(self, wallpaper_id: str) -> int:
        library = self._load_library()
        library.existing_video_path(library.get(wallpaper_id))
        library.activate(wallpaper_id)
        library.save()
        pid = self._daemon.start()
        self._autostart.enable()
        return pid

    def _deactivate(self) -> None:
        self._daemon.stop()
        self._autostart.disable()
        library = self._load_library()
        library.deactivate()
        library.save()

    def _delete(self, wallpaper_id: str) -> None:
        if self._load_library().active_id == wallpaper_id:
            self._deactivate()
        library = self._load_library()
        wallpaper = library.remove(wallpaper_id)
        library.save()
        library.discard_video(wallpaper)

    def _on_add(self, _button: Gtk.Button) -> None:
        dialog = AddVideoDialog(self)
        wallpaper = dialog.prompt(self._import_video)
        dialog.destroy()
        if wallpaper is not None:
            self._refresh(select_id=wallpaper.id)

    def _on_apply(self, _button: Gtk.Button) -> None:
        wallpaper_id = self._selected_id()
        if wallpaper_id is None:
            return
        try:
            require_mpv()
        except MpvNotFoundError:
            show_error(self, "mpv no está instalado", MPV_MISSING_TEXT)
            return
        try:
            pid = self._activate(wallpaper_id)
        except (WallpaperNotFoundError, VideoNotFoundError):
            show_error(self, "No se encuentra el archivo de video.")
            return
        except (LibrarySaveError, DaemonStartError, AutostartError) as error:
            show_error_detail(self, "No se pudo aplicar el wallpaper.", error)
            self._refresh()
            return
        self._refresh()
        GLib.timeout_add(DAEMON_START_CHECK_MS, self._check_daemon_started, pid)

    def _check_daemon_started(self, pid: int) -> bool:
        reap(pid)
        library = self._load_library()
        if library.active_id is not None and not is_daemon_process(pid):
            log_path = GLib.markup_escape_text(str(self._paths.log_file))
            show_error(
                self,
                "El wallpaper no pudo iniciarse.",
                f"Revisa el registro en <tt>{log_path}</tt>",
            )
        self._update_buttons()
        return False

    def _on_delete(self, _button: Gtk.Button) -> None:
        wallpaper_id = self._selected_id()
        if wallpaper_id is None:
            return
        name = self._library.get(wallpaper_id).display_name
        if not confirm(self, f"¿Eliminar «{name}»?", DELETE_DETAIL):
            return
        try:
            self._delete(wallpaper_id)
        except (WallpaperNotFoundError, LibrarySaveError, AutostartError) as error:
            show_error_detail(self, "No se pudo eliminar el wallpaper.", error)
        self._refresh()

    def _set_fps_limit(self, limit_fps: bool) -> int | None:
        settings = load_settings(self._paths.settings_file).with_limit_fps(limit_fps)
        save_settings(self._paths.settings_file, settings)
        if self._load_library().active_id is None:
            return None
        return self._daemon.start()

    def _on_fps_switch_changed(self, switch: Gtk.Switch, _param: object) -> None:
        try:
            pid = self._set_fps_limit(switch.get_active())
        except (SettingsSaveError, DaemonStartError) as error:
            show_error_detail(self, "No se pudo cambiar el límite de fps.", error)
            return
        if pid is not None:
            GLib.timeout_add(DAEMON_START_CHECK_MS, self._check_daemon_started, pid)

    def _on_deactivate(self, _button: Gtk.Button) -> None:
        try:
            self._deactivate()
        except (LibrarySaveError, AutostartError) as error:
            show_error_detail(self, "No se pudo desactivar el wallpaper.", error)
        self._refresh()
