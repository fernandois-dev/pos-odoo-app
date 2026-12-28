"""Pruebas de la actualizacion con un servidor local en lugar de GitHub."""

import functools
import hashlib
import http.server
import json
import threading

import pytest

import updater

NEW_EXE = b"programa nuevo" * 50_000


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture
def releases(tmp_path, monkeypatch):
    """Publica una version; retorna la funcion que lo hace."""
    root = tmp_path / "releases"
    server = http.server.ThreadingHTTPServer(
        ("127.0.0.1", 0), functools.partial(QuietHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(updater, "RELEASES_URL", f"http://127.0.0.1:{server.server_port}")
    monkeypatch.setattr(updater, "VERSION", "1.9.0")

    def publish(version, sha256=None):
        latest = root / "latest" / "download"
        files = root / "download" / f"v{version}"
        latest.mkdir(parents=True)
        files.mkdir(parents=True)
        (files / updater.EXE_NAME).write_bytes(NEW_EXE)
        (latest / "latest.json").write_text(json.dumps(
            {"version": version, "sha256": sha256 or hashlib.sha256(NEW_EXE).hexdigest()}))

    yield publish
    server.shutdown()
    server.server_close()


@pytest.fixture
def exe(tmp_path):
    path = tmp_path / "caja" / "POS_Odoo.exe"
    path.parent.mkdir()
    path.write_bytes(b"programa actual")
    return path


@pytest.mark.parametrize("version, newer", [
    ("1.10.0", True), ("2.0.0", True), ("1.9.0", False), ("1.8.9", False)])
def test_only_newer_versions_are_offered(releases, version, newer):
    releases(version)
    assert bool(updater.check_for_update()) is newer


def test_update_replaces_exe_and_opens_it(releases, exe, monkeypatch):
    releases("2.0.0")
    opened = []
    monkeypatch.setattr(updater.subprocess, "Popen", lambda args, **_kw: opened.append(args))
    progress = []
    new = updater.download_update(updater.check_for_update(), exe, progress.append)
    updater.install_and_restart(new, exe)
    assert exe.read_bytes() == NEW_EXE
    assert opened == [[str(exe)]] and progress[-1] == 100
    assert updater.remove_old_version(exe)
    assert [p.name for p in exe.parent.iterdir()] == [exe.name]


def test_damaged_download_is_discarded(releases, exe):
    releases("2.0.0", sha256="0" * 64)
    with pytest.raises(updater.UpdateError):
        updater.download_update(updater.check_for_update(), exe)
    assert [p.name for p in exe.parent.iterdir()] == [exe.name]


def test_cancelled_download_is_discarded(releases, exe):
    releases("2.0.0")
    with pytest.raises(updater.UpdateCancelled):
        updater.download_update(updater.check_for_update(), exe, is_cancelled=lambda: True)
    assert [p.name for p in exe.parent.iterdir()] == [exe.name]


def test_current_exe_is_restored_if_the_new_one_does_not_open(exe, monkeypatch):
    def fail(*_args, **_kw):
        raise OSError("bloqueado por el antivirus")

    monkeypatch.setattr(updater.subprocess, "Popen", fail)
    new = exe.with_name("nuevo")
    new.write_bytes(NEW_EXE)
    with pytest.raises(updater.UpdateError):
        updater.install_and_restart(new, exe)
    assert exe.read_bytes() == b"programa actual"
