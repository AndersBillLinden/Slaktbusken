# Design Document

## Overview

A mechanical version bump mirroring commit e126b0c (`git show e126b0c`), followed by verification and a build. No new components. The language is Python; no Correctness Properties apply because the change is configuration and text only.

## Changes

| File | Change |
|---|---|
| `pyproject.toml` | `version = "0.3.2"` |
| `assets/version_info.txt` | filevers/prodvers `(0, 3, 2, 0)`, FileVersion `0.3.2.0`, ProductVersion `0.3.2 beta` |
| `slaktbusken/__main__.py` | `setApplicationVersion("0.3.2")` |
| `slaktbusken/ui/main_window.py` | About text `v0.3.2 (beta)` |
| `README.md` | status line `version 0.3.2` |

A grep of the source for "0.3.1" outside `.kiro` found only these files, and no tests reference the version.

## Verification

Run long commands in the background, write output under `C:\temp\theme\` and read it back. Check the exe with `(Get-Item dist\Slaktbusken\Slaktbusken.exe).VersionInfo`.

## Error Handling

If a test or the build fails, report the failure and do not commit or tag.