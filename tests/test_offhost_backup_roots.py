"""The key of the web record must be in the off-host backup, and nothing outside HISTOR's own folders."""

import importlib.util
from pathlib import Path


def test_web_record_is_backed_up_and_only_when_it_exists(tmp_path):
    path = Path(__file__).parents[1] / "deploy" / "histor_offhost_backup.py"
    spec = importlib.util.spec_from_file_location("offhost", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.backup_roots(tmp_path) == []
    book = tmp_path / "var/lib/histor-web/book"
    book.mkdir(parents=True)
    (tmp_path / "var/lib/other").mkdir()
    assert module.backup_roots(tmp_path) == [book]
