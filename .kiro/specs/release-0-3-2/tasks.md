# Implementation Plan: release-0-3-2

## Overview

Bump to 0.3.2 (beta) mirroring e126b0c, verify, and build. Do not commit or tag.

## Tasks

- [x] 1. Bump version to 0.3.2 (beta)
  - [x] 1.1 Edit the five Version_Files to mirror `git show e126b0c`
    - `pyproject.toml`, `assets/version_info.txt`, `slaktbusken/__main__.py`, `slaktbusken/ui/main_window.py`, `README.md`
    - Grep for remaining "0.3.1" in source and report any; change other files only if a test asserts the version
    - _Requirements: 1.1, 1.2, 1.3, 1.4_

- [x] 2. Verify and build
  - [x] 2.1 Run `python scripts/run_mandatory_tests.py` in the background and poll until done
    - Write output to `C:\temp\theme\` and read it back
    - _Requirements: 2.1_

  - [x] 2.2 Run `venv\Scripts\python.exe build.py` in the background and poll until done
    - Confirm `dist/Slaktbusken/Slaktbusken.exe` exists and `VersionInfo` shows 0.3.2
    - Confirm `_internal/slaktbusken/ui/static/map_template.html` and `_internal/slaktbusken/data/sweden_counties.json` exist
    - _Requirements: 2.2, 2.3, 2.4_

## Notes

- No commit, tag or push is part of this spec.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["2.2"] }
  ]
}
```