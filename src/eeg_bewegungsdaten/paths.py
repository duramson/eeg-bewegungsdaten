"""Where downloaded and generated files live, and how they are written."""

from __future__ import annotations

import datetime as dt
import itertools
import json
import os
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq

from eeg_bewegungsdaten.schema import OutdatedFileError

ENV_VAR = "EEG_BEWEGUNGSDATEN_DIR"
# Rows per row group of the Parquet files, polars' default. Larger row groups make the files
# smaller, but take more memory to write: `ingest` would need more than 2 GB with 1024².
ROW_GROUP_ROWS = 512**2


class Outputs(NamedTuple):
    """The files that `ingest` and `mastr` write for one year and TSO."""

    text: Path
    clean: Path
    quarantine: Path
    report: Path
    mastr: Path
    mastr_report: Path
    # Lists text, clean, quarantine and report while `ingest` replaces them; see `write_pending`.
    pending: Path


class UnfinishedIngestError(OutdatedFileError):
    """Output files of a year and TSO that `ingest` began to replace and did not finish: some are
    new, some old. A kind of `OutdatedFileError`, so that whatever refuses outdated files refuses
    these too."""


def default_data_dir() -> Path:
    """`$EEG_BEWEGUNGSDATEN_DIR`, or `~/.eeg-bewegungsdaten`."""
    configured = os.environ.get(ENV_VAR)
    return Path(configured).expanduser() if configured else Path.home() / ".eeg-bewegungsdaten"


def raw_dir(data_dir: Path) -> Path:
    """Archive of the original files, one folder per upload."""
    return data_dir / "raw"


def text_dir(data_dir: Path) -> Path:
    """Every line with all fields as text, ``text/<year>/<tso>.parquet``."""
    return data_dir / "text"


def clean_dir(data_dir: Path) -> Path:
    """Parquet files in the common schema, ``clean/<year>/<tso>.parquet``."""
    return data_dir / "clean"


def quarantine_dir(data_dir: Path) -> Path:
    """Lines that could not be read, ``quarantine/<year>/<tso>.parquet``."""
    return data_dir / "quarantine"


def mastr_dir(data_dir: Path) -> Path:
    """Match of every clean row to the MaStR, ``mastr/<year>/<tso>.parquet``."""
    return data_dir / "mastr"


def reports_dir(data_dir: Path) -> Path:
    """Row counts and quality codes per file, ``reports/<year>/<tso>.json``."""
    return data_dir / "reports"


def export_dir(data_dir: Path) -> Path:
    """Dataset to share, ``export/eeg-bewegungsdaten-<year>.parquet`` and the source notes."""
    return data_dir / "export"


def anlage_id_path(data_dir: Path) -> Path:
    """Random id per TSO and Anlagenschluessel. It leads from the export back to the
    Anlagenschluessel, so it stays outside `export_dir`."""
    return data_dir / "anlage_id.parquet"


def output_paths(data_dir: Path, jahr: int, uenb: str) -> Outputs:
    name = f"{jahr}/{uenb}"
    return Outputs(
        text=text_dir(data_dir) / f"{name}.parquet",
        clean=clean_dir(data_dir) / f"{name}.parquet",
        quarantine=quarantine_dir(data_dir) / f"{name}.parquet",
        report=reports_dir(data_dir) / f"{name}.json",
        mastr=mastr_dir(data_dir) / f"{name}.parquet",
        mastr_report=reports_dir(data_dir) / f"{name}.mastr.json",
        pending=reports_dir(data_dir) / f"{name}.pending.json",
    )


def write_atomic(path: Path, write: Callable[[Path], object]) -> None:
    """Let `write` fill a temporary file next to `path`, then rename it, so that an aborted run
    never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        write(tmp)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write_text(path: Path, text: str) -> None:
    write_atomic(path, lambda tmp: tmp.write_text(text, encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_parquet(
    path: Path,
    frames: Iterable[pl.DataFrame],
    *,
    compression_level: int = 3,
    row_group_rows: int = ROW_GROUP_ROWS,
    descriptions: Mapping[str, str] | None = None,
) -> None:
    """Write `frames`, which share one schema, one after the other into the Parquet file `path`,
    so that only one frame and one row group are in memory; see `write_atomic`.

    The columns are compressed with zstd at `compression_level` and dictionary-encoded, except
    `zeile`: line numbers mostly rise by one, so delta encoding stores them in almost no space.
    polars cannot choose the encoding per column, so pyarrow writes the file. `descriptions`
    (column name -> text) go into the Arrow schema of the file, as metadata of each column."""

    def write(tmp: Path) -> None:
        tables = (group.to_arrow() for group in _row_groups(frames, row_group_rows))
        first = next(tables)
        schema = first.schema
        if descriptions is not None:
            schema = pa.schema(
                field.with_metadata({"description": descriptions[field.name]}) for field in schema
            )
        with pq.ParquetWriter(
            tmp,
            schema,
            compression="zstd",
            compression_level=compression_level,
            use_dictionary=[name for name in first.column_names if name != "zeile"],
            column_encoding={"zeile": "DELTA_BINARY_PACKED"},
        ) as writer:
            for table in itertools.chain([first], tables):
                writer.write_table(table, row_group_size=row_group_rows)

    write_atomic(path, write)


def _row_groups(frames: Iterable[pl.DataFrame], rows: int) -> Iterator[pl.DataFrame]:
    """`frames` joined and cut into frames of `rows` rows. The last one holds the rest; it is
    empty only if all frames are."""
    rest: pl.DataFrame | None = None
    for frame in frames:
        rest = frame if rest is None else pl.concat([rest, frame])
        while rest.height > rows:
            yield rest.head(rows)
            rest = rest.slice(rows)
    if rest is None:
        raise ValueError("Nothing to write")
    yield rest


def staged(path: Path) -> Path:
    """Where the new version of `path` waits until `finish_replacing` puts it in place."""
    return path.with_name(path.name + ".new")


def write_pending(data_dir: Path, pending: Path, paths: Sequence[Path]) -> None:
    """Write the list `pending` of `paths`, files in `data_dir` whose `staged` versions are
    complete. From then on, the readers that call `check_finished` refuse them, until
    `finish_replacing` has renamed them all; so they never take a mix of old and new files."""
    write_json(pending, {"replace": [path.relative_to(data_dir).as_posix() for path in paths]})


def finish_replacing(data_dir: Path, pending: Path) -> bool:
    """Do the renames that `pending` lists and that are still to do, then delete it; return
    whether it existed. A file without a staged version was renamed already. If a rename fails,
    `pending` stays, and the next call does the rest."""
    if not pending.is_file():
        return False
    for name in json.loads(pending.read_text(encoding="utf-8"))["replace"]:
        path = data_dir / name
        if staged(path).exists():
            staged(path).replace(path)
    pending.unlink()
    return True


def check_finished(path: Path) -> None:
    """Raise `UnfinishedIngestError` if `ingest` began to replace the files of the year and TSO
    of `path` (``clean/<year>/<tso>.parquet`` and the like) and did not finish."""
    year, tso = path.parent.name, path.stem
    pending = reports_dir(path.parents[2]) / year / f"{tso}.pending.json"  # as in `output_paths`
    if pending.exists():
        raise UnfinishedIngestError(
            f"{year} {tso}: ingest stopped while it replaced the output files; run 'ingest' again"
        )


def utc_now() -> str:
    """The current time in UTC to the second, as written into metadata and reports."""
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
