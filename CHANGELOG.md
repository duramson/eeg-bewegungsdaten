# Changelog

All notable changes of `eeg-bewegungsdaten`. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), the versions follow
[Semantic Versioning](https://semver.org/): before 1.0, a minor version may change commands,
options and columns.

## [Unreleased]

## [0.1.0] - 2026-12-01

The first release. It reads the EEG-Bewegungsdaten of 2016 to 2025.

### Added

- `links` lists the files on netztransparenz.de and the known files of earlier years, also when
  the page cannot be read.
- `download` keeps every file in a local archive with its SHA-256, downloads several files at a
  time with a limit per host, retries transient errors, resumes interrupted transfers and takes
  files gone from netztransparenz.de from the Wayback Machine. `verify` checks the archive.
- `ingest` reads every layout of 2016 to 2025 into one schema, in three Parquet layers (`text`,
  `clean`, `quarantine`), with codes for every problem it finds and a report per upload.
- `mastr` finds the plant of every clean row in the Marktstammdatenregister, through the database
  of open-MaStR, and links years without MaStR numbers through a bridge from later years.
- `export` writes a dataset to share: a random `anlage_id` instead of the plant key, a
  `datapackage.json` in OEMetadata v2, a datacard `README.md` and the sources.
- One column dictionary describes every column and code; the docs are checked against it.
- Outputs record the version of the tool and, for a run from a git checkout, its commit.

[Unreleased]: https://github.com/duramson/eeg-bewegungsdaten/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/duramson/eeg-bewegungsdaten/releases/tag/v0.1.0
