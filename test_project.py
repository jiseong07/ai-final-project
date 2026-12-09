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


def test_period_comparison_groups_records_by_iso_week():
    rows = [
        ("2026-01-05", "평일", Decimal("7.5")),
        ("2026-01-11", "주말", Decimal("8")),
        ("2026-01-12", "평일", Decimal("6")),
    ]

    summary = main.기간별_집계(rows, "주")

    assert summary == [
        {
            "기간": "2026-W02",
            "합계": Decimal("15.5"),
            "건수": 2,
            "평균": Decimal("7.75"),
        },
        {
            "기간": "2026-W03",
            "합계": Decimal("6"),
            "건수": 1,
            "평균": Decimal("6"),
        },
    ]


def test_period_comparison_groups_by_month_and_rejects_invalid_dates():
    rows = [
        ("2026-02-01", "주말", Decimal("6")),
        ("2026-01-31", "주말", Decimal("8")),
        ("2026-01-01", "평일", Decimal("7")),
    ]

    summary = main.기간별_집계(rows, "월")

    assert summary == [
        {
            "기간": "2026-01",
            "합계": Decimal("15"),
            "건수": 2,
            "평균": Decimal("7.5"),
        },
        {
            "기간": "2026-02",
            "합계": Decimal("6"),
            "건수": 1,
            "평균": Decimal("6"),
        },
    ]

    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        main.기간별_집계([("not-a-date", "평일", Decimal("7"))], "월")


def test_period_comparison_rejects_unknown_period():
    with pytest.raises(ValueError, match="기간"):
        main.기간별_집계([], "일")


def test_main_uses_cli_domain_and_config_default(monkeypatch):
    selected = []

    def fake_settings(name=None):
        selected.append(name)
        return config.DOMAINS["수면기록"]

    monkeypatch.setattr(main.config, "설정", fake_settings)
    monkeypatch.setattr(main, "읽기", lambda _path: [])

    main.main(["수면기록"])
    main.main([])

    assert selected == ["수면기록", None]


def test_main_passes_cli_domain_to_gui(monkeypatch):
    received = []

    class FakeRoot:
        def mainloop(self):
            pass

    monkeypatch.setattr(
        main,
        "화면만들기",
        lambda **kwargs: received.append(kwargs["설정값"]) or FakeRoot(),
    )

    main.main(["수면기록", "--gui"])

    assert received == [config.DOMAINS["수면기록"]]
