# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-21

## [0.1.0] - 2026-12-21

### Added

- Readers for memory lists as text, Markdown, JSON and CSV, with the assistant taken from the file name
  or from `assistant:path`.
- Checks for secrets and identity numbers to delete now, sensitive categories, stale facts,
  contradictions between assistants and duplicates, in English, Spanish and Portuguese.
- Report, per-assistant `--checklist`, merged `--profile` and `--json` output.
- `memaudit how` with where to find the memories in each assistant and a prompt to list them.
