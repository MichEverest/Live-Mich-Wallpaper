from __future__ import annotations

from gi.repository import Gdk, Wnck

COVERING_WINDOW_TYPES = (Wnck.WindowType.NORMAL, Wnck.WindowType.DIALOG)


def overlaps(geometry: tuple[int, int, int, int], area: Gdk.Rectangle) -> bool:
    x, y, width, height = geometry
    return (
        x < area.x + area.width
        and area.x < x + width
        and y < area.y + area.height
        and area.y < y + height
    )


class DesktopCoverWatcher:
    def __init__(self, monitor_area: Gdk.Rectangle) -> None:
        self._monitor_area = monitor_area
        self._screen = Wnck.Screen.get_default()
        self._screen.force_update()

    def is_covered(self) -> bool:
        workspace = self._screen.get_active_workspace()
        return any(self._covers(window, workspace) for window in self._screen.get_windows())

    def _covers(self, window: Wnck.Window, workspace: Wnck.Workspace | None) -> bool:
        if window.get_window_type() not in COVERING_WINDOW_TYPES:
            return False
        if window.is_minimized():
            return False
        if workspace is not None and not window.is_visible_on_workspace(workspace):
            return False
        if not (window.is_maximized() or window.is_fullscreen()):
            return False
        return overlaps(window.get_geometry(), self._monitor_area)
