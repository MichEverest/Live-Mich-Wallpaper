from __future__ import annotations

from gi.repository import GLib, Gtk


def show_message(
    parent: Gtk.Window,
    message_type: Gtk.MessageType,
    title: str,
    secondary_markup: str | None = None,
) -> None:
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=message_type,
        buttons=Gtk.ButtonsType.OK,
        text=title,
    )
    if secondary_markup:
        dialog.format_secondary_markup(secondary_markup)
    dialog.run()
    dialog.destroy()


def show_error(parent: Gtk.Window, title: str, secondary_markup: str | None = None) -> None:
    show_message(parent, Gtk.MessageType.ERROR, title, secondary_markup)


def show_error_detail(parent: Gtk.Window, title: str, error: Exception) -> None:
    show_error(parent, title, GLib.markup_escape_text(str(error)))


def show_warning(parent: Gtk.Window, title: str) -> None:
    show_message(parent, Gtk.MessageType.WARNING, title)


def confirm(parent: Gtk.Window, title: str, detail: str) -> bool:
    dialog = Gtk.MessageDialog(
        transient_for=parent,
        modal=True,
        message_type=Gtk.MessageType.QUESTION,
        buttons=Gtk.ButtonsType.YES_NO,
        text=title,
    )
    dialog.format_secondary_text(detail)
    response = dialog.run()
    dialog.destroy()
    return response == Gtk.ResponseType.YES
