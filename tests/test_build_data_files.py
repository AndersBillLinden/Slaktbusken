"""Verify build.py bundles every runtime data file of the slaktbusken package.

Parses ``--add-data=SRC;DEST`` entries from build.py as text (no PyInstaller).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD_PY = ROOT / "build.py"
PACKAGE = ROOT / "slaktbusken"

_EXCLUDED_SUFFIXES = {".py", ".pyc", ".pyi", ".ui", ".qrc"}
_EXCLUDED_NAMES = {".gitkeep"}
_ADD_DATA_RE = re.compile(r'"--add-data=([^;"]+);([^"]+)"')


def _add_data_entries() -> list[tuple[str, str]]:
    text = BUILD_PY.read_text(encoding="utf-8")
    return [(s, d) for s, d in _ADD_DATA_RE.findall(text)]


def _runtime_data_files() -> list[Path]:
    files = []
    for path in PACKAGE.rglob("*"):
        if not path.is_file():
            continue
        if "__pycache__" in path.parts:
            continue
        if path.suffix in _EXCLUDED_SUFFIXES or path.name in _EXCLUDED_NAMES:
            continue
        files.append(path)
    return sorted(files)


def _is_covered(file: Path, entries: list[tuple[str, str]]) -> bool:
    for src, _dest in entries:
        source = ROOT / src
        if file == source:
            return True
        if source.is_dir() and source in file.parents:
            return True
    return False


def test_build_script_has_add_data_entries():
    assert _add_data_entries(), "No --add-data entries found in build.py"


def test_every_runtime_data_file_is_bundled():
    entries = _add_data_entries()
    uncovered = [
        p.relative_to(ROOT).as_posix()
        for p in _runtime_data_files()
        if not _is_covered(p, entries)
    ]
    assert not uncovered, (
        "Runtime data files not covered by any --add-data entry in build.py:\n"
        + "\n".join(uncovered)
    )


def test_add_data_sources_exist():
    missing = [s for s, _ in _add_data_entries() if not (ROOT / s).exists()]
    assert not missing, f"--add-data sources do not exist: {missing}"


def test_add_data_destinations_match_source_layout():
    """A file maps to its parent dir; a dir maps to itself."""
    wrong = []
    for src, dest in _add_data_entries():
        source = ROOT / src
        expected = (
            Path(src).as_posix()
            if source.is_dir()
            else Path(src).parent.as_posix()
        )
        if Path(dest).as_posix() != expected:
            wrong.append(f"{src} -> {dest} (expected {expected})")
    assert not wrong, "Unexpected --add-data destinations:\n" + "\n".join(wrong)
