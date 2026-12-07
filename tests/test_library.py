from pathlib import Path

import pytest

from live_mich_wallpaper.library import (
    Library,
    VideoImportError,
    VideoNotFoundError,
    WallpaperNotFoundError,
)


@pytest.fixture
def library_file(tmp_path: Path) -> Path:
    return tmp_path / "data" / "library.json"


@pytest.fixture
def videos_dir(tmp_path: Path) -> Path:
    return tmp_path / "data" / "videos"


@pytest.fixture
def library(library_file: Path, videos_dir: Path) -> Library:
    return Library.load(library_file, videos_dir)


@pytest.fixture
def source_video(tmp_path: Path) -> Path:
    path = tmp_path / "mi video.mp4"
    path.write_bytes(b"fake video data")
    return path


def test_missing_file_gives_empty_library(library: Library) -> None:
    assert library.wallpapers == ()
    assert library.active is None


def test_corrupt_file_gives_empty_library(library_file: Path, videos_dir: Path) -> None:
    library_file.parent.mkdir(parents=True)
    library_file.write_text("{ esto no es json", encoding="utf-8")
    library = Library.load(library_file, videos_dir)
    assert library.wallpapers == ()
    assert library.active_id is None


def test_unexpected_json_shape_gives_empty_library(library_file: Path, videos_dir: Path) -> None:
    library_file.parent.mkdir(parents=True)
    library_file.write_text('["items"]', encoding="utf-8")
    assert Library.load(library_file, videos_dir).wallpapers == ()


def test_invalid_entries_and_unknown_active_are_ignored(
    library_file: Path, videos_dir: Path
) -> None:
    library_file.parent.mkdir(parents=True)
    library_file.write_text(
        '{"items": [{"id": "a", "file": "a_x.mp4"}, {"name": "sin id"}, 7], "active": "zzz"}',
        encoding="utf-8",
    )
    library = Library.load(library_file, videos_dir)
    assert [wallpaper.id for wallpaper in library.wallpapers] == ["a"]
    assert library.active_id is None


def test_add_copies_video_and_registers_it(library: Library, source_video: Path) -> None:
    wallpaper = library.add(source_video, "Mi video", "Una descripción")
    assert library.wallpapers == (wallpaper,)
    assert wallpaper.file == f"{wallpaper.id}_mi video.mp4"
    assert library.video_path(wallpaper).read_bytes() == b"fake video data"
    assert library.existing_video_path(wallpaper) == library.video_path(wallpaper)
    assert source_video.exists()


def test_add_missing_source_raises_and_registers_nothing(library: Library, tmp_path: Path) -> None:
    with pytest.raises(VideoImportError):
        library.add(tmp_path / "no-existe.mp4", "Nada")
    assert library.wallpapers == ()


def test_activate_and_deactivate(library: Library, source_video: Path) -> None:
    wallpaper = library.add(source_video, "Mi video")
    library.activate(wallpaper.id)
    assert library.active == wallpaper
    library.deactivate()
    assert library.active is None


def test_activate_unknown_raises(library: Library) -> None:
    with pytest.raises(WallpaperNotFoundError):
        library.activate("desconocido")


def test_remove_clears_active_and_discards_video(library: Library, source_video: Path) -> None:
    wallpaper = library.add(source_video, "Mi video")
    library.activate(wallpaper.id)
    removed = library.remove(wallpaper.id)
    library.discard_video(removed)
    assert library.wallpapers == ()
    assert library.active is None
    assert not library.video_path(wallpaper).exists()


def test_remove_unknown_raises(library: Library) -> None:
    with pytest.raises(WallpaperNotFoundError):
        library.remove("desconocido")


def test_existing_video_path_raises_when_video_is_gone(
    library: Library, source_video: Path
) -> None:
    wallpaper = library.add(source_video, "Mi video")
    library.discard_video(wallpaper)
    with pytest.raises(VideoNotFoundError):
        library.existing_video_path(wallpaper)


def test_save_and_load_round_trip(
    library: Library, library_file: Path, videos_dir: Path, source_video: Path
) -> None:
    first = library.add(source_video, "Primero", "uno")
    second = library.add(source_video, "Segundo")
    library.activate(second.id)
    library.save()

    reloaded = Library.load(library_file, videos_dir)
    assert reloaded.wallpapers == (first, second)
    assert reloaded.active == second
    assert not library_file.with_name("library.json.tmp").exists()
