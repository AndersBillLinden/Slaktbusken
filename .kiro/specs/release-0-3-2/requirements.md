# Requirements Document

## Introduction

Release Släktbusken 0.3.2 (beta). The version is bumped from 0.3.1 in the same five files changed by commit e126b0c, and the Windows executable is built.

## Glossary

- **Släktbusken**: The Python/PySide6 genealogy application.
- **Version_Files**: `pyproject.toml`, `assets/version_info.txt`, `slaktbusken/__main__.py`, `slaktbusken/ui/main_window.py`, `README.md`.
- **Build_Script**: `build.py`, run with `venv\Scripts\python.exe`.
- **Executable**: `dist/Slaktbusken/Slaktbusken.exe`.

## Requirements

### Requirement 1

**User Story:** As a maintainer, I want the version bumped to 0.3.2 (beta) everywhere 0.3.1 appeared, so that the release is consistent.

#### Acceptance Criteria

1. THE Version_Files SHALL state version 0.3.2 in exactly the places where e126b0c set 0.3.1.
2. THE `assets/version_info.txt` file SHALL set filevers and prodvers to (0, 3, 2, 0), FileVersion to '0.3.2.0' and ProductVersion to '0.3.2 beta'.
3. THE main window About text SHALL read "Släktbusken v0.3.2 (beta)".
4. WHEN a test asserts the version string, THE test SHALL expect 0.3.2.

### Requirement 2

**User Story:** As a maintainer, I want the build verified, so that the release artifact is trustworthy.

#### Acceptance Criteria

1. WHEN `python scripts/run_mandatory_tests.py` is run, THE test suite SHALL pass.
2. WHEN the Build_Script is run, THE Build_Script SHALL complete successfully and produce the Executable.
3. THE Executable file version properties SHALL show 0.3.2.
4. THE build output SHALL contain `_internal/slaktbusken/ui/static/map_template.html` and `_internal/slaktbusken/data/sweden_counties.json` under `dist/Slaktbusken`.