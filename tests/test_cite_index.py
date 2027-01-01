"""The citation page keeps a DOI it has verified while Zenodo is down, and never adds an unverified one."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("histor_cite_index", Path(__file__).resolve().parent.parent / "scripts" / "cite_index.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def setup(tmp_path):
    (tmp_path / "zenodo.json").write_text(json.dumps({"2026-11-02": "10.5281/zenodo.1", "2026-12-07": "10.5281/zenodo.2"}))
    (tmp_path / "cite").mkdir()
    (tmp_path / "cite" / "CITATIONS.bib").write_text(C.bib_entry("2026-11-02", "10.5281/zenodo.1", None))


def test_zenodo_down(tmp_path, monkeypatch):
    setup(tmp_path)

    def down(url):
        raise OSError("HTTP Error 500")
    monkeypatch.setattr(C, "get_json", down)
    assert C.zenodo_snapshots(tmp_path) == {"2026-11-02": "10.5281/zenodo.1"}


def test_a_record_that_answers_something_else_is_left_out(tmp_path, monkeypatch):
    setup(tmp_path)
    monkeypatch.setattr(C, "get_json", lambda url: {"doi": "10.5281/zenodo.1", "metadata": {"version": "2026-10-20"}})
    assert C.zenodo_snapshots(tmp_path) == {}
