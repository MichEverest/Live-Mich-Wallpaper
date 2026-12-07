from pathlib import Path

from live_mich_wallpaper.mpv_ipc import command_status
from live_mich_wallpaper.settings import Settings, load_settings, save_settings


def test_missing_settings_limit_fps_by_default(tmp_path: Path) -> None:
    assert load_settings(tmp_path / "settings.json") == Settings(limit_fps=True)


def test_corrupt_settings_fall_back_to_default(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("no es json", encoding="utf-8")
    assert load_settings(path) == Settings()


def test_wrong_type_falls_back_to_default(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text('{"limit_fps": "si"}', encoding="utf-8")
    assert load_settings(path) == Settings()


def test_settings_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "data" / "settings.json"
    save_settings(path, Settings().with_limit_fps(False))
    assert load_settings(path) == Settings(limit_fps=False)


def test_command_status_reads_mpv_reply() -> None:
    reply = b'{"event":"pause"}\n{"data":null,"request_id":0,"error":"success"}\n'
    assert command_status(reply) == "success"


def test_command_status_without_reply() -> None:
    assert command_status(b"") == "sin respuesta de mpv"
