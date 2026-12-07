from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from gi.repository import Gtk

from live_mich_wallpaper.library import LibrarySaveError, VideoImportError, Wallpaper
from live_mich_wallpaper.ui.dialogs import show_error_detail, show_warning

DIALOG_WIDTH = 460
GRID_SPACING = 10
GRID_COLUMN_SPACING = 12
GRID_MARGIN = 12


@dataclass(frozen=True)
class VideoSubmission:
    source: Path
    name: str
    description: str


class InvalidSubmissionError(Exception):
    pass


def default_name(path: Path) -> str:
    return path.stem


class AddVideoDialog(Gtk.Dialog):
    def __init__(self, parent: Gtk.Window) -> None:
        super().__init__(title="Añadir video", transient_for=parent, modal=True)
        self.add_buttons("Cancelar", Gtk.ResponseType.CANCEL, "Guardar", Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)
        self.set_default_size(DIALOG_WIDTH, -1)
        self._chooser = self._build_chooser()
        self._name_entry = Gtk.Entry(activates_default=True, hexpand=True)
        self._description_entry = Gtk.Entry(activates_default=True, hexpand=True)
        self._description_entry.set_placeholder_text("Opcional")
        self.get_content_area().add(self._build_form())
        self.show_all()

    def _build_chooser(self) -> Gtk.FileChooserButton:
        chooser = Gtk.FileChooserButton(
            title="Selecciona un video", action=Gtk.FileChooserAction.OPEN
        )
        video_filter = Gtk.FileFilter()
        video_filter.set_name("Videos")
        video_filter.add_mime_type("video/*")
        chooser.add_filter(video_filter)
        chooser.set_hexpand(True)
        chooser.connect("file-set", self._on_file_set)
        return chooser

    def _build_form(self) -> Gtk.Grid:
        grid = Gtk.Grid(
            row_spacing=GRID_SPACING, column_spacing=GRID_COLUMN_SPACING, margin=GRID_MARGIN
        )
        rows = (
            ("Video:", self._chooser),
            ("Nombre:", self._name_entry),
            ("Descripción:", self._description_entry),
        )
        for row, (label, widget) in enumerate(rows):
            grid.attach(Gtk.Label(label=label, xalign=1), 0, row, 1, 1)
            grid.attach(widget, 1, row, 1, 1)
        return grid

    def _selected_path(self) -> Path | None:
        filename = self._chooser.get_filename()
        return Path(filename) if filename else None

    def _on_file_set(self, _chooser: Gtk.FileChooserButton) -> None:
        path = self._selected_path()
        if path is None or self._name_entry.get_text().strip():
            return
        self._name_entry.set_text(default_name(path))

    def _fill_missing_name(self, path: Path) -> str:
        name = self._name_entry.get_text().strip()
        if name:
            return name
        name = default_name(path)
        self._name_entry.set_text(name)
        return name

    def submission(self) -> VideoSubmission:
        path = self._selected_path()
        if path is None or not path.is_file():
            raise InvalidSubmissionError("Selecciona un archivo de video.")
        name = self._fill_missing_name(path)
        if not name:
            raise InvalidSubmissionError("El nombre es obligatorio.")
        description = self._description_entry.get_text().strip()
        return VideoSubmission(path, name, description)

    def prompt(self, import_video: Callable[[VideoSubmission], Wallpaper]) -> Wallpaper | None:
        while self.run() == Gtk.ResponseType.OK:
            try:
                return import_video(self.submission())
            except InvalidSubmissionError as problem:
                show_warning(self, str(problem))
            except (VideoImportError, LibrarySaveError) as error:
                show_error_detail(self, "No se pudo copiar el video.", error)
        return None
