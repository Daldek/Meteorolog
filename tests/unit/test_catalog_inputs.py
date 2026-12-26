"""Tests for reading tables and parsing dates and instants (catalog inputs)."""

import datetime as dt
import json
from pathlib import Path

import numpy as np
import pytest
from szkarpawa import InputDataError, InvalidParameterError, NotFoundError

from meteorolog.catalog.inputs import (
    SeriesColumns,
    Table,
    parse_dates,
    parse_times,
    read_table,
)

FIXTURES = Path(__file__).parents[1] / "fixtures"
CLIMATE_EXPORT = FIXTURES / "meteo_daily.csv"
"""Obserwator's daily export of a meteorological station (``meteo_daily.csv``)."""


def write(directory: Path, name: str, content: str | bytes, encoding: str = "utf-8"):
    """Write a test file and return its path."""
    path = directory / name
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_bytes(content.encode(encoding))
    return path


def failure(call, exc_type=InputDataError):
    """Run ``call`` and return the expected error."""
    with pytest.raises(exc_type) as caught:
        call()
    return caught.value


# --- files ----------------------------------------------------------------------------


class TestReadTableCsv:
    """CSV dialects and damage."""

    def test_comma_separated_with_header(self, tmp_path):
        """Plain comma CSV: columns in file order, cells stripped."""
        path = write(tmp_path, "a.csv", "date, flow\n2020-01-01, 1.5\n2020-01-02,2\n")
        table = read_table(path)
        assert isinstance(table, Table)
        assert table.columns == ("date", "flow")
        assert table.n_rows == 2
        assert table.data["flow"] == ["1.5", "2"]
        assert table.source == path

    def test_semicolon_is_detected_from_the_header(self, tmp_path):
        """A semicolon header selects the semicolon, decimal commas stay in cells."""
        path = write(tmp_path, "a.csv", "date;flow\n2020-01-01;1,5\n2020-01-02;2,25\n")
        table = read_table(path)
        assert table.columns == ("date", "flow")
        assert table.data["flow"] == ["1,5", "2,25"]

    def test_quoted_fields_keep_delimiters_and_quotes(self, tmp_path):
        """Quoted cells may contain the delimiter and doubled quotes."""
        path = write(tmp_path, "a.csv", 'name,note\nA,"x, y"\nB,"say ""hi"""\n')
        assert read_table(path).data["note"] == ["x, y", 'say "hi"']

    def test_utf8_bom_is_ignored(self, tmp_path):
        """A BOM does not become part of the first column name."""
        path = write(tmp_path, "a.csv", b"\xef\xbb\xbfdate,flow\n2020-01-01,1\n")
        assert read_table(path).columns == ("date", "flow")

    def test_crlf_and_lf_and_blank_lines(self, tmp_path):
        """Line endings and blank lines do not matter."""
        crlf = write(tmp_path, "crlf.csv", "a,b\r\n1,2\r\n\r\n3,4\r\n\r\n")
        lf = write(tmp_path, "lf.csv", "\na,b\n1,2\n3,4\n")
        assert (
            read_table(crlf).data
            == read_table(lf).data
            == {"a": ["1", "3"], "b": ["2", "4"]}
        )

    def test_polish_text_is_read_as_utf8(self, tmp_path):
        """Non-ASCII text survives."""
        path = write(tmp_path, "a.csv", "stacja,uwagi\nŁódź,zażółć gęślą jaźń\n")
        assert read_table(path).data["uwagi"] == ["zażółć gęślą jaźń"]

    def test_header_only_file_has_no_rows(self, tmp_path):
        """A header without data is a valid, empty table."""
        table = read_table(write(tmp_path, "a.csv", "a,b\n"))
        assert (table.columns, table.n_rows) == (("a", "b"), 0)

    def test_trailing_delimiters_are_tolerated(self, tmp_path):
        """An empty trailing header cell is dropped; empty extra cells are ignored."""
        path = write(tmp_path, "a.csv", "a;b;\n1;2;\n3;4;\n")
        table = read_table(path)
        assert table.columns == ("a", "b")
        assert table.data == {"a": ["1", "3"], "b": ["2", "4"]}

    def test_ragged_row_is_reported_with_its_number(self, tmp_path):
        """A row with too few cells names the row."""
        path = write(tmp_path, "a.csv", "a,b,c\n1,2,3\n4,5\n")
        error = failure(lambda: read_table(path))
        assert error.code == "data_error"
        assert error.details["reason"] == "ragged_row"
        assert (
            error.details["row"],
            error.details["cells"],
            error.details["expected"],
        ) == (2, 2, 3)
        assert error.details["path"] == str(path)

    def test_row_with_extra_content_is_ragged(self, tmp_path):
        """Extra non-empty cells are an error, not silently dropped."""
        path = write(tmp_path, "a.csv", "a,b\n1,2,3\n")
        assert failure(lambda: read_table(path)).details["reason"] == "ragged_row"

    def test_duplicate_column_names(self, tmp_path):
        """Ambiguous headers are rejected up front."""
        path = write(tmp_path, "a.csv", "q,q,x\n1,2,3\n")
        error = failure(lambda: read_table(path))
        assert error.details["reason"] == "duplicate_column"
        assert error.details["columns"] == ["q"]

    def test_empty_file(self, tmp_path):
        """An empty file or one with only blank lines is ``empty``."""
        for content in ("", "\n\n  \n"):
            error = failure(
                lambda content=content: read_table(write(tmp_path, "e.csv", content))
            )
            assert error.details["reason"] == "empty"

    def test_not_utf8_is_an_encoding_error_with_a_hint(self, tmp_path):
        """A Windows-1250 file is reported as such, with advice."""
        path = write(tmp_path, "a.csv", "stacja;opad\nŁódź;1\n", encoding="cp1250")
        error = failure(lambda: read_table(path))
        assert error.details["reason"] == "encoding"
        assert "UTF-8" in error.hint

    def test_missing_file_is_not_found(self, tmp_path):
        """A file that does not exist is ``not_found`` with its path."""
        path = tmp_path / "nope.csv"
        error = failure(lambda: read_table(path), NotFoundError)
        assert error.code == "not_found"
        assert error.details == {"path": str(path), "reason": "path_missing"}

    def test_directory_is_not_a_file(self, tmp_path):
        """A directory is a data error, not a crash."""
        error = failure(lambda: read_table(tmp_path))
        assert error.details["reason"] == "not_a_file"

    def test_blank_path_is_a_validation_error(self):
        """An empty path is a wrong option value."""
        error = failure(lambda: read_table("  "), InvalidParameterError)
        assert error.details["reason"] == "empty"

    def test_oversized_cell_is_invalid_csv(self, tmp_path):
        """The csv module's field limit is reported as a data error."""
        path = write(tmp_path, "a.csv", "a,b\n1," + "x" * 200_000 + "\n")
        assert failure(lambda: read_table(path)).details["reason"] == "invalid_csv"

    def test_unreadable_file_is_a_data_error(self, tmp_path, monkeypatch):
        """A permission problem is ``data_error`` (unreadable), not a crash."""
        path = write(tmp_path, "a.csv", "a\n1\n")

        def deny(self, *args, **kwargs):
            raise PermissionError(13, "Permission denied", str(path))

        monkeypatch.setattr(Path, "open", deny)
        error = failure(lambda: read_table(path))
        assert error.code == "data_error"
        assert error.details == {"path": str(path), "reason": "unreadable"}

    def test_a_directory_refused_as_windows_does_is_not_a_file(
        self, tmp_path, monkeypatch
    ):
        """Windows refuses to open a directory with ``PermissionError``."""

        def deny(self, *args, **kwargs):
            raise PermissionError(13, "Permission denied", str(self))

        monkeypatch.setattr(Path, "open", deny)
        error = failure(lambda: read_table(tmp_path))
        assert error.details == {"path": str(tmp_path), "reason": "not_a_file"}


class TestReadTableJson:
    """JSON shapes."""

    def test_list_of_records(self, tmp_path):
        """Records become columns; missing keys become ``None``."""
        data = [{"d": "2020-01-01", "q": 1.5}, {"d": "2020-01-02"}]
        table = read_table(write(tmp_path, "a.json", json.dumps(data)))
        assert table.columns == ("d", "q")
        assert table.data == {"d": ["2020-01-01", "2020-01-02"], "q": [1.5, None]}

    def test_object_of_columns(self, tmp_path):
        """Equal-length lists are columns."""
        table = read_table(
            write(tmp_path, "a.json", '{"values": [1, 2], "dates": ["a", "b"]}')
        )
        assert table.columns == ("values", "dates")
        assert table.n_rows == 2

    def test_columns_of_different_length_are_rejected(self, tmp_path):
        """Ragged columns are a data error."""
        error = failure(
            lambda: read_table(write(tmp_path, "a.json", '{"a": [1], "b": [1, 2]}'))
        )
        assert error.details["reason"] == "ragged_columns"

    def test_plain_list_of_numbers_is_one_column_called_values(self, tmp_path):
        """The simplest series file."""
        table = read_table(write(tmp_path, "a.json", "[1, 2.5, null]"))
        assert table.columns == ("values",)
        assert table.data["values"] == [1, 2.5, None]

    @pytest.mark.parametrize(
        "content", ["[]", "{}", '"text"', "[true, false]", "[[1], [2]]", "3"]
    )
    def test_unsupported_shapes(self, tmp_path, content):
        """Anything else is a ``shape`` (or ``empty``) error."""
        error = failure(lambda: read_table(write(tmp_path, "a.json", content)))
        assert error.details["reason"] in ("shape", "empty")

    def test_invalid_json_reports_the_position(self, tmp_path):
        """Syntax errors carry line and column (as the ``json`` module counts them)."""
        path = write(tmp_path, "a.json", '{"a": [1,\n 2,]}')
        error = failure(lambda: read_table(path))
        assert error.details["reason"] == "invalid_json"
        assert error.details["line"] == 2
        # Python 3.13 points at the trailing comma (3), Python 3.12 at the bracket (4).
        assert error.details["column"] in (3, 4)

    def test_nan_literal_is_rejected(self, tmp_path):
        """``NaN`` is not JSON; a missing value is ``null``."""
        error = failure(lambda: read_table(write(tmp_path, "a.json", "[1, NaN]")))
        assert error.details["reason"] == "invalid_json"
        assert "null" in str(error)

    def test_json_bom_is_ignored(self, tmp_path):
        """Windows editors add a BOM to JSON files."""
        table = read_table(write(tmp_path, "a.json", b"\xef\xbb\xbf[1, 2]"))
        assert table.n_rows == 2

    def test_format_is_sniffed_for_other_suffixes(self, tmp_path):
        """Unknown suffixes are JSON when they start with ``[`` or ``{``, else CSV."""
        assert read_table(write(tmp_path, "a.dat", "[1, 2]")).columns == ("values",)
        assert read_table(write(tmp_path, "b.dat", "a,b\n1,2\n")).columns == ("a", "b")

    def test_json_suffix_wins_over_content(self, tmp_path):
        """A ``.json`` file that is not JSON is an error, never parsed as CSV."""
        error = failure(lambda: read_table(write(tmp_path, "a.json", "a,b\n1,2\n")))
        assert error.details["reason"] == "invalid_json"


class TestRecords:
    """``Table.records``."""

    def test_csv_records_are_strings(self, tmp_path):
        """CSV cells stay text; the consumer converts."""
        path = write(tmp_path, "a.csv", "name,x\nA,1.5\n")
        assert read_table(path).records() == [{"name": "A", "x": "1.5"}]

    def test_json_records_keep_types(self, tmp_path):
        """JSON values keep their types, nested lists included."""
        data = [{"segment_id": 3, "upstream_ids": [1, 2], "length_km": 2.0}]
        assert read_table(write(tmp_path, "a.json", json.dumps(data))).records() == data


class TestColumnResolution:
    """Column lookup rules."""

    @pytest.fixture
    def table(self):
        return read_table(CLIMATE_EXPORT)

    def test_exact_name(self, table):
        """The full header text always works."""
        assert table.resolve_column("P [mm]") == "P [mm]"

    def test_name_without_unit_suffix(self, table):
        """``P`` finds ``P [mm]`` but not ``P_flag``."""
        assert table.resolve_column("P") == "P [mm]"
        assert table.resolve_column("Tmax") == "Tmax [degC]"

    def test_missing_column_lists_the_available_ones(self, table):
        """The error names the option, the column and what exists."""
        error = failure(
            lambda: table.resolve_column("Z", option="precipitation_column")
        )
        assert error.code == "data_error"
        assert error.details["reason"] == "missing_column"
        assert error.details["column"] == "Z"
        assert error.details["option"] == "precipitation_column"
        assert "P [mm]" in error.details["available"]
        assert "Available columns" in error.hint

    def test_ambiguous_short_name(self, tmp_path):
        """Two columns that shorten to the same name need the full name."""
        path = write(tmp_path, "a.csv", "Q [m3/s],Q [l/s]\n1,2\n")
        error = failure(lambda: read_table(path).resolve_column("Q"))
        assert error.details["reason"] == "ambiguous_column"


class TestNumbers:
    """Number parsing of cells."""

    def test_decimal_comma_and_missing_tokens(self, tmp_path):
        """Polish decimals load; empty and NA-like cells are NaN."""
        rows = [
            "1,5",
            "2.5",
            "",
            "NaN",
            "na",
            "N/A",
            "null",
            "None",
            "1e3",
            " 7 ",
            "-0,25",
            ".5",
        ]
        path = write(
            tmp_path,
            "a.csv",
            "k,v\n" + "\n".join(f'{i},"{r}"' for i, r in enumerate(rows)) + "\n",
        )
        values = read_table(path).numbers("v")
        expected = [
            1.5,
            2.5,
            np.nan,
            np.nan,
            np.nan,
            np.nan,
            np.nan,
            np.nan,
            1000.0,
            7.0,
            -0.25,
            0.5,
        ]
        np.testing.assert_array_equal(values, np.array(expected))
        assert values.dtype == np.float64

    @pytest.mark.parametrize(
        "cell",
        [
            "abc",
            "1,234.5",
            "1 234",
            "12 mm",
            "inf",
            "-Infinity",
            "1e999",
            "0x10",
            "1_000",
        ],
    )
    def test_malformed_numbers_name_row_column_and_value(self, tmp_path, cell):
        """A bad cell is a data error pointing at it (1-based data row)."""
        path = write(tmp_path, "a.csv", f'd,v\nx,1\ny,2\nz,"{cell}"\n')
        error = failure(lambda: read_table(path).numbers("v"))
        assert error.details["reason"] == "bad_number"
        assert (error.details["column"], error.details["row"]) == ("v", 3)
        assert error.details["value"] == cell

    def test_json_cells(self, tmp_path):
        """JSON numbers, null and numeric text are accepted; booleans are not."""
        path = write(tmp_path, "a.json", '{"v": [1, 2.5, null, "3,5"]}')
        np.testing.assert_array_equal(
            read_table(path).numbers("v"), [1, 2.5, np.nan, 3.5]
        )
        path = write(tmp_path, "b.json", '{"v": [1, true]}')
        error = failure(lambda: read_table(path).numbers("v"))
        assert error.details["row"] == 2

    @pytest.mark.parametrize(
        "content",
        [
            '{"v": [1e999]}',
            '{"v": [1' + "0" * 400 + "]}",
            '{"v": [[1]]}',
            '{"v": [{"a": 1}]}',
        ],
    )
    def test_json_cells_that_are_not_finite_numbers(self, tmp_path, content):
        """Overflowing numbers and containers are bad cells, never crashes."""
        error = failure(
            lambda: read_table(write(tmp_path, "a.json", content)).numbers("v")
        )
        assert error.details["reason"] == "bad_number"
        assert error.details["row"] == 1


class TestDates:
    """ISO date parsing of cells."""

    def test_iso_dates(self, tmp_path):
        """ISO dates give ``datetime64[D]``; a midnight time part is ignored."""
        path = write(
            tmp_path,
            "a.csv",
            "d\n2024-02-29\n2024-03-01T00:00:00\n2024-03-02 00:00\n 2024-03-03 \n",
        )
        dates = read_table(path).dates("d")
        assert dates.dtype == np.dtype("datetime64[D]")
        assert list(dates.astype(str)) == [
            "2024-02-29",
            "2024-03-01",
            "2024-03-02",
            "2024-03-03",
        ]

    @pytest.mark.parametrize(
        "cell",
        [
            "29.02.2024",
            "2024-02-30",
            "2023-02-29",
            "2024-02",
            "2024",
            "2024-2-9",
            "2024-02-29T08:30:00",
            "2024-02-29T00:00:00+01:00",
            "yesterday",
            "",
            "20240229",
        ],
    )
    def test_non_iso_or_impossible_dates(self, tmp_path, cell):
        """Only real ``YYYY-MM-DD`` calendar dates (at most with a midnight time)."""
        path = write(tmp_path, "a.csv", f'k,d\n1,2024-01-01\n2,"{cell}"\n')
        error = failure(lambda: read_table(path).dates("d"))
        assert error.details["reason"] == "bad_date"
        assert (error.details["column"], error.details["row"]) == ("d", 2)
        assert error.details["value"] == cell
        assert "2024-02-29" in error.hint


class TestTimes:
    """ISO 8601 instant parsing of cells: UTC, to the second."""

    @pytest.mark.filterwarnings("ignore:Times without a zone")
    def test_a_zone_an_offset_or_none_give_utc(self, tmp_path):
        """``Z`` and no zone are UTC; an offset is taken off, a fraction dropped."""
        path = write(
            tmp_path,
            "a.csv",
            "time\n"
            "2026-01-31T13:00:00Z\n"
            "2026-01-31T14:10:00+01:00\n"
            "2026-01-31T09:20:00-0400\n"
            "2026-01-31 13:30\n"
            "2026-01-31T13:40:59.999z\n"
            "2026-01-01T00:50:00+01:00\n",
        )
        times = read_table(path).times("time")
        assert times.dtype == np.dtype("datetime64[s]")
        assert list(times.astype(str)) == [
            "2026-01-31T13:00:00",
            "2026-01-31T13:10:00",
            "2026-01-31T13:20:00",
            "2026-01-31T13:30:00",
            "2026-01-31T13:40:59",
            "2025-12-31T23:50:00",
        ]

    @pytest.mark.parametrize(
        "cell",
        [
            "2026-01-31",
            "2026-01-31T13Z",
            "2026-01-31T24:00:00Z",
            "2026-02-29T13:00:00Z",
            "2026-01-31T13:00:00+01",
            "2026-01-31T13:00:00 UTC",
            "31.01.2026 13:00",
            "1769864400",
            "",
        ],
    )
    def test_non_iso_or_impossible_instants(self, tmp_path, cell):
        """Only real instants with hours and minutes, a zone ``Z`` or an offset."""
        path = write(tmp_path, "a.csv", f'k,time\n1,2026-01-31T12:00:00Z\n2,"{cell}"\n')
        error = failure(lambda: read_table(path).times("time"))
        assert error.details["reason"] == "bad_time"
        assert (error.details["column"], error.details["row"]) == ("time", 2)
        assert error.details["value"] == cell
        assert error.details["path"] == str(path)
        assert "2026-01-31T13:00:00Z" in error.hint


# --- inline lists ---------------------------------------------------------------------


class TestParseDates:
    """Inline ISO dates."""

    def test_python_dates_and_numpy_arrays_are_accepted(self):
        """Library users may pass ``date`` objects or arrays."""
        dates = parse_dates([dt.date(2020, 1, 1), dt.date(2020, 1, 2)])
        assert dates.dtype == np.dtype("datetime64[D]")
        assert list(dates.astype(str)) == ["2020-01-01", "2020-01-02"]
        arr = np.array(["2020-01-01", "2020-01-02"], dtype="datetime64[D]")
        assert list(parse_dates(arr).astype(str)) == ["2020-01-01", "2020-01-02"]

    def test_bad_inline_date(self):
        """An inline date that is not ISO names the option."""
        error = failure(lambda: parse_dates(["01.01.2020"]), InvalidParameterError)
        assert error.details["option"] == "dates"
        assert error.details["reason"] == "bad_date"

    def test_datetime_objects_must_be_midnight(self):
        """``datetime`` values are dates only when they have no time of day."""
        dates = parse_dates([dt.datetime(2020, 1, 1), np.datetime64("2020-01-02")])
        assert list(dates.astype(str)) == ["2020-01-01", "2020-01-02"]
        error = failure(
            lambda: parse_dates([dt.datetime(2020, 1, 1, 8)]), InvalidParameterError
        )
        assert error.details["reason"] == "bad_date"

    def test_nat_in_a_datetime_array_is_rejected(self):
        """An array with a missing date is not a series index."""
        dates = np.array(["2020-01-01", "NaT"], dtype="datetime64[D]")
        error = failure(lambda: parse_dates(dates), InvalidParameterError)
        assert (error.details["reason"], error.details["row"]) == ("bad_date", 2)

    def test_dates_must_be_a_list(self):
        """Text and numbers are not date lists."""
        for dates in ("2020-01-01", 5):
            error = failure(
                lambda dates=dates: parse_dates(dates), InvalidParameterError
            )
            assert error.details == {"option": "dates", "reason": "wrong_type"}


class TestParseTimes:
    """Inline ISO 8601 instants (the ``times`` of a sub-daily series)."""

    @pytest.mark.filterwarnings("ignore:Times without a zone")
    def test_a_zone_an_offset_or_none_give_utc(self):
        """``Z`` and no zone are UTC; an offset is taken off, a fraction dropped."""
        times = parse_times(
            [
                "2026-01-01T00:30:00+01:00",
                "2026-01-01T00:00:00Z",
                "2026-01-01T00:10:30.75",
            ]
        )
        assert times.dtype == np.dtype("datetime64[s]")
        assert list(times.astype(str)) == [
            "2025-12-31T23:30:00",
            "2026-01-01T00:00:00",
            "2026-01-01T00:10:30",
        ]

    def test_python_datetimes_and_numpy_arrays_are_accepted(self):
        """An aware ``datetime`` is converted to UTC, a naive one is UTC."""
        plus_two = dt.timezone(dt.timedelta(hours=2))
        times = parse_times(
            [
                dt.datetime(2026, 1, 1, 1, 0, tzinfo=plus_two),
                dt.datetime(2026, 1, 1, 0, 0, 0, 500_000),
            ]
        )
        assert list(times.astype(str)) == [
            "2025-12-31T23:00:00",
            "2026-01-01T00:00:00",
        ]
        arr = np.array(
            ["2026-01-01T00:00:00", "2026-01-01T01:00:00"], dtype="datetime64[s]"
        )
        assert list(parse_times(arr).astype(str)) == [
            "2026-01-01T00:00:00",
            "2026-01-01T01:00:00",
        ]

    def test_a_bad_instant_names_the_option_its_row_and_value(self):
        """A date without a time of day is not an instant."""
        error = failure(
            lambda: parse_times(["2026-01-01T00:00:00Z", "2026-01-01"]),
            InvalidParameterError,
        )
        assert error.details == {
            "option": "times",
            "reason": "bad_time",
            "row": 2,
            "value": "2026-01-01",
        }

    def test_nat_in_a_datetime_array_is_rejected(self):
        """An array with a missing instant is not a series index."""
        times = np.array(["2026-01-01T00:00:00", "NaT"], dtype="datetime64[s]")
        error = failure(lambda: parse_times(times), InvalidParameterError)
        assert (error.details["reason"], error.details["row"]) == ("bad_time", 2)

    def test_times_must_be_a_list(self):
        """Text and numbers are not lists of instants."""
        for times in ("2026-01-01T00:00:00Z", 5):
            error = failure(
                lambda times=times: parse_times(times), InvalidParameterError
            )
            assert error.details == {"option": "times", "reason": "wrong_type"}


# --- series documents -----------------------------------------------------------------


class TestSeriesDocuments:
    """A ``hydrolog-series/1``, alone or in Archiwista's hand-off (ADR-0068)."""

    DAILY = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q",
        "variable": "Q",
        "unit": "m3/s",
        "step": "day",
        "dates": ["2024-01-01", "2024-01-02", "2024-01-03"],
        "values": [1.5, None, 2.0],
    }
    ANNUAL = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q max",
        "variable": "Q",
        "unit": "m3/s",
        "step": "year",
        "statistic": "max",
        "year_type": "hydrological",
        "years": [2001, 2002, 2004],
        "values": [10.0, None, 12.5],
    }
    LINES = {
        "attribution": [
            "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej "
            "– Państwowy Instytut Badawczy"
        ],
        "terms_notice": [
            "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
        ],
    }

    @staticmethod
    def handoff(payload, **extra):
        return {
            "schema": "nogat-handoff/1",
            "created_at": "2026-11-21T10:00:00Z",
            "producer": {"tool": "archiwista", "version": "0.3.2"},
            "subject": "Raba",
            "provenance": {"series": {"source": "imgw-pib"}},
            "payload": payload,
            **extra,
        }

    def test_daily_values_are_the_columns_date_and_variable(self, tmp_path):
        path = write(tmp_path, "raba.json", json.dumps(self.DAILY))
        table = read_table(path)
        assert table.columns == ("date", "Q")
        assert table.series == SeriesColumns(
            value="Q", date="date", year=None, unit="m3/s"
        )
        assert table.dates("date").astype(str).tolist() == self.DAILY["dates"]
        values = table.numbers("Q")
        assert np.isnan(values[1]) and values[2] == 2.0

    def test_annual_values_in_a_handoff_keep_their_years_and_lines(self, tmp_path):
        doc = self.handoff(self.ANNUAL, **self.LINES)
        path = write(tmp_path, "raba.handoff.json", json.dumps(doc, ensure_ascii=False))
        table = read_table(path)
        lines = table.attribution.to_dict()
        assert self.LINES["attribution"][0] in lines["attribution"]
        assert self.LINES["terms_notice"][0] in lines["terms_notice"]
        assert table.series == SeriesColumns(
            value="Q", date=None, year="year", unit="m3/s"
        )
        assert table.data["year"] == [2001, 2002, 2004]

    def test_a_handoff_of_a_network_is_refused(self, tmp_path):
        doc = self.handoff({"schema": "hydrolog-network/1", "nodes": []})
        path = write(tmp_path, "siec.handoff.json", json.dumps(doc))
        error = failure(lambda: read_table(path))
        assert error.details["reason"] == "handoff_payload"
        assert error.details["value"] == "hydrolog-network/1"

    @pytest.mark.parametrize(
        ("change", "reason"),
        [
            ({"step": "month"}, "invalid_value"),
            ({"dates": None}, "wrong_type"),
            ({"values": [1.0, "2", 3.0]}, "wrong_type"),
            ({"values": [1.0, True, 3.0]}, "wrong_type"),
            ({"values": [1.0, 2.0]}, "length_mismatch"),
            ({"variable": "Q [m3/s]"}, "invalid_value"),
            ({"variable": "date"}, "duplicate_column"),
            ({"name": ""}, "wrong_type"),
        ],
    )
    def test_a_series_that_breaks_its_schema_is_a_data_error(
        self, tmp_path, change, reason
    ):
        path = write(tmp_path, "raba.json", json.dumps({**self.DAILY, **change}))
        assert failure(lambda: read_table(path)).details["reason"] == reason

    def test_a_missing_field_is_named(self, tmp_path):
        annual = {key: value for key, value in self.ANNUAL.items() if key != "years"}
        path = write(tmp_path, "raba.json", json.dumps(annual))
        error = failure(lambda: read_table(path))
        assert (error.details["reason"], error.details["fields"]) == (
            "missing_field",
            ["years"],
        )

    def test_an_unknown_year_type_is_refused(self, tmp_path):
        doc = {**self.ANNUAL, "year_type": "x"}
        path = write(tmp_path, "raba.json", json.dumps(doc))
        error = failure(lambda: read_table(path))
        assert (error.details["reason"], error.details["field"]) == (
            "invalid_value",
            "year_type",
        )


def test_the_json_export_of_obserwator_is_read_as_its_csv(tmp_path):
    line = "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej"
    line += " – Państwowy Instytut Badawczy"
    export = {
        "schema": "obserwator-series-export/1",
        "variables": {"Q": {"unit": "m3/s", "note": "Daily mean"}},
        "attribution": [line],
        "terms_notice": [],
        "columns": {
            "date": ["2023-11-01", "2023-11-02"],
            "Q": [1.5, None],
            "Q_flag": ["value", "missing"],
        },
    }
    path = write(tmp_path, "q.json", json.dumps(export, ensure_ascii=False))

    table = read_table(path)

    assert table.columns == ("date", "Q [m3/s]", "Q_flag")
    assert table.data["Q [m3/s]"] == [1.5, None]
    assert line in table.attribution.to_dict()["attribution"]
