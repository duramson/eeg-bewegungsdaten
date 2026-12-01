from __future__ import annotations

from pathlib import Path

import polars as pl
import pyarrow.parquet as pq
import pytest

from eeg_bewegungsdaten.paths import write_parquet

SCHEMA = pl.Schema({"uenb": pl.String(), "zeile": pl.Int32()})


def lines(first: int, last: int) -> pl.DataFrame:
    return pl.DataFrame(
        {"uenb": ["amprion"] * (last - first), "zeile": range(first, last)}, schema=SCHEMA
    )


def test_write_parquet_cuts_the_frames_into_row_groups(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"
    frames = [lines(2, 5), lines(5, 5), lines(5, 6), lines(6, 11)]

    write_parquet(path, frames, row_group_rows=4)

    assert pl.read_parquet(path).equals(pl.concat(frames))
    meta = pq.read_metadata(path)
    assert [meta.row_group(i).num_rows for i in range(meta.num_row_groups)] == [4, 4, 1]
    columns = meta.row_group(0)
    assert "RLE_DICTIONARY" in columns.column(0).encodings
    assert "DELTA_BINARY_PACKED" in columns.column(1).encodings
    assert list(tmp_path.iterdir()) == [path]


def test_write_parquet_of_empty_frames_keeps_the_schema(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"

    write_parquet(path, [lines(2, 2), lines(2, 2)])

    assert pl.read_parquet(path).equals(lines(2, 2))


def test_write_parquet_needs_a_frame(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="Nothing to write"):
        write_parquet(tmp_path / "rows.parquet", [])
    assert list(tmp_path.iterdir()) == []
