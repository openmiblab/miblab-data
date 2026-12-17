import sys
import zipfile
from pathlib import Path

import pytest

import miblab_data.storage as storage

DATASET = "test_dataset"


@pytest.fixture
def fake_archive(tmp_path, monkeypatch):
    """A local stand-in for the archive containing one small zip file."""
    archive = tmp_path / "archive"
    zip_path = archive / "external" / "Test" / "testdata.zip"
    zip_path.parent.mkdir(parents=True)
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("hello.txt", "hello")

    monkeypatch.setitem(storage.ARCHIVE, sys.platform, str(archive))
    monkeypatch.setitem(
        storage.DATASETS,
        DATASET,
        {
            "path": Path("external") / "Test" / "testdata.zip",
            "description": "Dataset for testing.",
        },
    )
    return archive


@pytest.fixture
def dest(tmp_path):
    return tmp_path / "downloads"


def test_fetch_extracts_and_cleans_up(fake_archive, dest):
    result = Path(storage.fetch(DATASET, dest))

    assert result == dest / "testdata"
    assert (result / "hello.txt").read_text() == "hello"
    # The zip and any temporary folder are removed
    assert not (dest / "testdata.zip").exists()
    assert not (dest / "testdata.partial").exists()


def test_fetch_skips_download_if_folder_exists(fake_archive, dest, monkeypatch):
    result = Path(storage.fetch(DATASET, dest))
    marker = result / "marker.txt"
    marker.write_text("local change")

    # Make the archive unreachable: a cached dataset must not need it
    monkeypatch.setitem(storage.ARCHIVE, sys.platform, str(fake_archive / "gone"))
    again = Path(storage.fetch(DATASET, dest))

    assert again == result
    assert marker.exists()


def test_fetch_redownloads_if_existing_folder_is_empty(fake_archive, dest):
    (dest / "testdata").mkdir(parents=True)

    result = Path(storage.fetch(DATASET, dest))

    assert (result / "hello.txt").exists()


def test_fetch_force_replaces_existing_folder(fake_archive, dest):
    result = Path(storage.fetch(DATASET, dest))
    marker = result / "marker.txt"
    marker.write_text("local change")

    again = Path(storage.fetch(DATASET, dest, force=True))

    assert again == result
    assert not marker.exists()  # old copy was deleted
    assert (again / "hello.txt").exists()  # fresh copy is in place


def test_fetch_force_keeps_existing_copy_if_download_fails(fake_archive, dest):
    result = Path(storage.fetch(DATASET, dest))

    # Corrupt the zip in the archive
    (fake_archive / "external" / "Test" / "testdata.zip").write_bytes(b"not a zip")

    with pytest.raises(RuntimeError, match="not a valid zip"):
        storage.fetch(DATASET, dest, force=True)

    assert (result / "hello.txt").exists()  # existing copy untouched
    assert not (dest / "testdata.partial").exists()
    assert not (dest / "testdata.zip").exists()


def test_fetch_unknown_dataset(dest):
    with pytest.raises(ValueError, match="Unknown dataset"):
        storage.fetch("does_not_exist", dest)


def test_fetch_archive_not_found(fake_archive, dest, monkeypatch):
    monkeypatch.setitem(storage.ARCHIVE, sys.platform, str(fake_archive / "gone"))

    with pytest.raises(FileNotFoundError, match="Archive not found"):
        storage.fetch(DATASET, dest)


def test_fetch_file_missing_in_archive(fake_archive, dest):
    (fake_archive / "external" / "Test" / "testdata.zip").unlink()

    with pytest.raises(FileNotFoundError, match="does not exist"):
        storage.fetch(DATASET, dest)


# ---- Integration test against the real archive ----

def _real_archive_available() -> bool:
    path = storage.ARCHIVE.get(sys.platform)
    try:
        return path is not None and Path(path).exists()
    except OSError:
        return False


@pytest.mark.skipif(
    not _real_archive_available(),
    reason="Real archive not reachable (not on university network/VPN?)",
)
def test_fetch_real_kellner_model(tmp_path):
    result = Path(storage.fetch("kellner_cortex_medulla_model", tmp_path))

    assert result.is_dir()
    assert any(result.iterdir())
    assert not (tmp_path / "kidneymodel.zip").exists()

    # Second call is a cache hit, force fetches a fresh copy
    assert Path(storage.fetch("kellner_cortex_medulla_model", tmp_path)) == result
    forced = Path(storage.fetch("kellner_cortex_medulla_model", tmp_path, force=True))
    assert forced == result
    assert any(forced.iterdir())