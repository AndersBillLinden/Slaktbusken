# Requirements Document

## Introduction

In the PyInstaller-built executable (v0.3.1) the map window does not open, while `python -m slaktbusken` works. `build.py` does not bundle `slaktbusken/ui/static/map_template.html`, so `MapDialog._load_map` raises FileNotFoundError, which the windowed exe swallows. `slaktbusken/data/sweden_counties.json` is also not bundled, so county lookup silently returns nothing in the exe. This feature bundles the missing runtime data files and adds a regression test that detects future omissions.

## Glossary

- **Build_Script**: The file `build.py`, which invokes PyInstaller with `--add-data` arguments.
- **Spec_File**: The file `Slaktbusken.spec`, which PyInstaller regenerates on each run of the Build_Script.
- **Runtime_Data_File**: A non-Python file under the `slaktbusken` package that the application reads at runtime. These are `ui/static/map_template.html`, `data/sweden_counties.json`, and the SVG files under `ui/icons`.
- **Coverage_Test**: The unit test in `tests/test_build_data_files.py`.
- **Executable_Bundle**: The folder `dist/Slaktbusken/` produced by the Build_Script.

## Requirements

### Requirement 1: Bundle map template

**User Story:** As a user of the executable, I want the map window to open, so that I can see places on a map.

#### Acceptance Criteria

1. THE Build_Script SHALL pass an `--add-data` argument that bundles `slaktbusken/ui/static` to `slaktbusken/ui/static`.
2. WHEN the Build_Script completes, THE Executable_Bundle SHALL contain `_internal/slaktbusken/ui/static/map_template.html`.

### Requirement 2: Bundle county data

**User Story:** As a user of the executable, I want county lookup to work, so that Swedish places show their county.

#### Acceptance Criteria

1. THE Build_Script SHALL pass an `--add-data` argument that bundles `slaktbusken/data/sweden_counties.json` to `slaktbusken/data`.
2. WHEN the Build_Script completes, THE Executable_Bundle SHALL contain `_internal/slaktbusken/data/sweden_counties.json`.

### Requirement 3: Regression test

**User Story:** As a developer, I want a test that fails when a runtime data file is not bundled, so that this bug does not recur.

#### Acceptance Criteria

1. THE Coverage_Test SHALL enumerate every non-Python file under the `slaktbusken` package, excluding `.py`, `.pyc`, `.pyi`, `__pycache__` content, `.gitkeep`, `.ui` form sources and `.qrc` resource sources.
2. IF a Runtime_Data_File is not covered by an `--add-data` entry in the Build_Script, THEN THE Coverage_Test SHALL fail and name the uncovered file.
3. THE Coverage_Test SHALL run without invoking PyInstaller.

### Requirement 4: Spec file consistency

**User Story:** As a maintainer, I want the Spec_File to stay consistent with the Build_Script, so that both produce the same bundle.

#### Acceptance Criteria

1. WHEN the Build_Script runs, THE Spec_File SHALL list the same data entries as the Build_Script.
