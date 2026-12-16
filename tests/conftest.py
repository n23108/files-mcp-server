from pathlib import Path

import pytest
from pyfakefs.fake_filesystem import FakeFilesystem


@pytest.fixture
def root(fs: FakeFilesystem) -> Path:
    folder = Path("/workspace/root").resolve()
    (folder / "sub").mkdir(parents=True)
    (folder / "notes.txt").write_text("hello world\nsecond line", encoding="utf-8")
    (folder / "report.pdf").write_bytes(b"%PDF-1.4 \xff\xfe")
    (folder / "sub" / "deep.txt").write_text("Hello again", encoding="utf-8")
    return folder
