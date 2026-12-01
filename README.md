# eeg-bewegungsdaten

Download, archive and clean the EEG-Bewegungsdaten: the per-plant payments under the German
Renewable Energy Sources Act (EEG) that the four transmission system operators (TSOs) publish
every year. The tool reads the files of 2016 to 2025 ([which files exist][data-status]) and
writes one Parquet table per year and TSO in a common schema. `mastr` finds the plant of every
clean row in the Marktstammdatenregister (MaStR); `export` writes a dataset to share without the plant
keys.

> This project is unofficial and not affiliated with netztransparenz.de or the TSOs.

Status: alpha. Commands, options and columns may still change between versions; the
[changelog][changelog] lists every change.

The files hold personal data and have no settled license. Read the
[data license][data-license] before you download older years or share anything derived
from them.

## Prerequisites

- Python 3.10 or newer, and [uv](https://docs.astral.sh/uv/) for step 3. uv also installs the
  tool.
- Disk space: about 4.3 GB in the data folder for all years (1 GB of downloaded files), and about
  10 GB for the MaStR database that `mastr` needs.
- Memory: up to 4.2 GB for `mastr` and 5 GB for `export`; `ingest` needs 1.3 GB at most.
- No account: neither netztransparenz.de nor the MaStR asks for one.

## Install

```bash
uv tool install eeg-bewegungsdaten
```

`pipx install eeg-bewegungsdaten` works as well. `pip install eeg-bewegungsdaten` installs it into
the current environment, such as that of a notebook. To work on the code, clone the repository
and run `uv sync`; then put `uv run` in front of each command (see [Development][development]).

## Quick start

Run the steps in this order. The times are for all years on a current laptop, the sizes those of
the outputs of 2016 to 2025 in October 2026. `--year 2025` limits a step to one year; `mastr` still
reads every year that `ingest` wrote, for its [bridge][bridge].

1. **Download** the files into the local archive in `~/.eeg-bewegungsdaten`. Needs nothing.

   ```bash
   eeg-bewegungsdaten download
   ```

   About 1 GB (170 MB for 2025). The time depends on the servers: one file after the other, all
   years took about ten minutes in October 2026; it now downloads several files at a time. It
   prints one line per file with size, time, speed and source.

2. **Read** the files into Parquet. Needs step 1.

   ```bash
   eeg-bewegungsdaten ingest
   ```

   About three minutes (25 seconds for 2025); writes about 1.9 GB. It prints rows, clean rows and
   quarantined lines per upload, with the error codes of the quarantine.

3. **Build the MaStR database** with [open-MaStR](https://github.com/OpenEnergyPlatform/open-MaStR),
   once. Needs nothing from the steps before.

   ```bash
   uvx --from "git+https://github.com/OpenEnergyPlatform/open-MaStR@develop" python -c "from open_mastr import Mastr; Mastr().download(data=['solar', 'wind', 'biomass', 'hydro', 'gsgk', 'storage', 'deleted_units'])"
   ```

   Downloads the MaStR export of 2.4 GB, keeps it and writes a database of 7.2 GB, both in
   `~/.open-MaStR`. The time depends on the line; it was not measured. open-MaStR prints its own
   progress. Why `develop` and what to check is in [Get the MaStR data][get-mastr-data].

4. **Match** the rows with the MaStR. Needs steps 2 and 3.

   ```bash
   eeg-bewegungsdaten mastr
   ```

   About four minutes (two for 2025); writes about 270 MB. It prints the share of rows and of EEG
   payments matched, per year and TSO.

5. **Export** a dataset to share. Needs step 4.

   ```bash
   eeg-bewegungsdaten export
   ```

   About 75 seconds; writes 1.06 GB (176 MB for 2025). It prints rows, plants, the share matched
   and the file size per year. Read [Pseudonymous, not anonymous][pseudonymous] before you share
   it.

`eeg-bewegungsdaten verify` checks the archive against the recorded SHA-256 at any time.

## Documentation

- [The data][data]: what the files hold and how the TSOs publish them
- [Data status][data-status]: which files exist for which year and TSO, and where
- [Usage][usage]: the commands and their options, how downloads and outputs are kept safe
- [Output][output]: the files, their columns, summing energy, quality checks
- [Matching with the MaStR][mastr]: open-MaStR, how rows are matched, the bridge
- [Export][export]: the dataset to share, its columns and metadata, `anlage_id`
- [Data license][data-license]: what the law allows, personal data, the MaStR license
- [Development][development]: tests and workflows; see also [CONTRIBUTING.md][contributing]
- [Findings][findings]: what the files hold, and how well the tool reads and matches them
- [Analyses][analysis]: scripts that use the output, such as the full-load hours of wind
  per district

## Moved sections

Earlier versions of this README held the whole manual. Its sections are now in `docs/`. The
datacards of earlier exports and other sites link to these:

- <a id="summing-energy"></a>Summing energy: [docs/output.md][summing-energy]
- <a id="add-mastr-data"></a>Add MaStR data: [docs/mastr.md][add-mastr-data]
- <a id="personal-data"></a>Personal data: [docs/data-license.md][personal-data]
- <a id="data-license"></a>Data license: [docs/data-license.md][data-license]
- <a id="columns-of-the-export"></a>Columns of the export: [docs/export.md][export-columns]

## License

Copyright (C) 2026 Cedrik Theesen. The code is under the
[GNU Affero General Public License, version 3 or later][license]. For the data, see the
[data license][data-license].

<!-- Absolute links, so that they also work on PyPI -->
[changelog]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/CHANGELOG.md
[contributing]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/CONTRIBUTING.md
[license]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/LICENSE
[analysis]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/analysis/README.md
[data-license]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/data-license.md
[personal-data]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/data-license.md#personal-data
[data-status]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/data-status.md
[data]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/data.md
[development]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/development.md
[export]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/export.md
[export-columns]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/export.md#columns-of-the-export
[pseudonymous]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/export.md#pseudonymous-not-anonymous
[findings]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/findings.md
[mastr]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/mastr.md
[add-mastr-data]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/mastr.md#add-mastr-data
[get-mastr-data]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/mastr.md#get-the-mastr-data-with-open-mastr
[bridge]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/mastr.md#the-bridge
[output]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/output.md
[summing-energy]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/output.md#summing-energy
[usage]: https://github.com/duramson/eeg-bewegungsdaten/blob/main/docs/usage.md
