from decimal import Decimal
from pathlib import Path
import re

import config
import main
import pytest


def test_selected_sleep_csv_loads_96_records():
    csv_path = Path(__file__).parent / "data" / "수면기록.csv"

    rows = main.읽기(str(csv_path))

    assert len(rows) == 96
    assert set(rows[0]) == {"날짜", "구분", "시간"}


def test_missing_csv_error_is_not_silenced(tmp_path):
    missing_path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        main.읽기(str(missing_path))


def test_clean_accepts_decimal_hours_and_inclusive_maximum():
    rows = [
        {"날짜": "2026-01-01", "구분": "평일", "시간": "7.5"},
        {"날짜": "2026-01-02", "구분": "평일", "시간": "24"},
    ]

    kept, discarded = main.정제(rows, config.설정())

    assert [row[2] for row in kept] == [Decimal("7.5"), Decimal("24")]
    assert sum(discarded.values()) == 0


def test_clean_counts_empty_non_numeric_non_finite_and_out_of_range_values():
    rows = [
        {"날짜": "2026-01-01", "구분": "평일", "시간": ""},
        {"날짜": "2026-01-02", "구분": "평일", "시간": "sleep"},
        {"날짜": "2026-01-03", "구분": "평일", "시간": "NaN"},
        {"날짜": "2026-01-04", "구분": "평일", "시간": "Infinity"},
        {"날짜": "2026-01-05", "구분": "평일", "시간": "-0.1"},
        {"날짜": "2026-01-06", "구분": "평일", "시간": "24.1"},
    ]

    kept, discarded = main.정제(rows, config.설정())

    assert kept == []
    assert discarded == {
        "수치가 비어 있음": 1,
        "숫자가 아님": 3,
        "범위 밖": 2,
    }


def test_report_prints_category_totals_counts_maxima_and_empty_result(capsys):
    rows = [
        ("2026-01-01", "평일", Decimal("7.5")),
        ("2026-01-02", "평일", Decimal("6.5")),
        ("2026-01-03", "주말", Decimal("6")),
        ("2026-01-04", "주말", Decimal("8")),
    ]

    main.분석하고_출력하기(rows, config.설정())
    output = capsys.readouterr().out

    assert re.search(r"평일\s+14\.0\s+시간", output)
    assert re.search(r"주말\s+14\s+시간", output)
    assert re.search(r"평일\s+2\s+건", output)
    assert re.search(r"주말\s+2\s+건", output)
    assert re.search(r"주말\s+8\s+시간", output)
    assert re.search(r"평일\s+7\.5\s+시간", output)
    assert "전체 평균: 7.0 시간" in output

    main.분석하고_출력하기([], config.설정())

    assert "전체 평균: 분석할 행이 없습니다" in capsys.readouterr().out
