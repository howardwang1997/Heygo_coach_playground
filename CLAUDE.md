# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

- Repository name: `Heygo_coach_playground`
- Currently an empty playground repository with no tracked source files
- Configured for Python development (Python-focused `.gitignore` in place)
- No concrete tooling or frameworks have been committed yet

## Tooling and Commands

**No project-specific commands are currently defined.** There is no:
- `pyproject.toml`, `requirements.txt`, or `setup.cfg`
- `Makefile` or task runner configuration
- Test files or test configuration (e.g., `pytest.ini`)

When working in this repository:
- Re-scan for Python tooling once files are added (especially `pyproject.toml`, `requirements.txt`, `Makefile`, or `tests/` directory)
- Derive commands from configuration files rather than assuming specific frameworks

## Architecture and Structure

**No established code architecture exists yet.** No `src/`, `app/`, or package directory is currently in version control.

Tracked files:
- `.gitignore` - Standard Python ignore rules
- `LICENSE` - Unlicense
- `README.md` - Repository title only
- `WARP.md` - Guidance for WARP terminal

When code is added:
- Infer architecture from package/module layout (e.g., top-level package, `src/` layout, or notebooks)
- Read high-level entry points (e.g., CLI scripts, `main.py`, framework-specific modules) to understand structure before making changes
