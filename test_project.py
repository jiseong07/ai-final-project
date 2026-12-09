import csv
from decimal import Decimal
from pathlib import Path
import re

import config
import main
import pytest


def test_선택한_수면기록_CSV를_96행_읽는다():
    csv_path = Path(__file__).parent / "data" / "수면기록.csv"

    rows = main.읽기(str(csv_path))

    assert len(rows) == 96
    assert set(rows[0]) == {"날짜", "구분", "시간"}


def test_현재_작업폴더와_무관하게_CSV를_읽는다(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)

    main.main(["수면기록"])

    assert "읽은 행 수: 96" in capsys.readouterr().out


def test_없는_CSV_오류를_숨기지_않는다(tmp_path):
    missing_path = tmp_path / "missing.csv"

    with pytest.raises(FileNotFoundError):
        main.읽기(str(missing_path))


def test_소수_시간과_최댓값을_유효하게_처리한다():
    rows = [
        {"날짜": "2026-01-01", "구분": "평일", "시간": "7.5"},
        {"날짜": "2026-01-02", "구분": "평일", "시간": "24"},
    ]

    kept, discarded = main.정제(rows, config.설정())

    assert [row[2] for row in kept] == [Decimal("7.5"), Decimal("24")]
    assert sum(discarded.values()) == 0


def test_빈값과_잘못된_숫자와_범위초과를_구분한다():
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


def test_출력에_분류별_통계와_빈결과를_표시한다(capsys, tmp_path):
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

    csv_path = tmp_path / "summary.csv"
    main.main(["수면기록", "--export-csv", str(csv_path)])
    with csv_path.open(encoding="utf-8", newline="") as output_file:
        exported = list(csv.DictReader(output_file))
    assert exported == [
        {"분류": "평일", "합계": "465.1"},
        {"분류": "주말", "합계": "216.1"},
    ]

    empty_csv_path = tmp_path / "empty.csv"
    main.분석하고_출력하기([], config.설정(), str(empty_csv_path))
    assert "전체 평균: 분석할 행이 없습니다" in capsys.readouterr().out
    with empty_csv_path.open(encoding="utf-8", newline="") as output_file:
        reader = csv.DictReader(output_file)
        assert reader.fieldnames == ["분류", "합계"]
        assert list(reader) == []


def test_주별_집계가_ISO_주차로_묶는다():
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


def test_월별_집계와_잘못된_날짜를_검증한다():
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


def test_지원하지_않는_기간을_거부한다():
    with pytest.raises(ValueError, match="기간"):
        main.기간별_집계([], "일")


def test_명령줄_도메인과_기본설정을_사용한다(monkeypatch):
    selected = []

    def fake_settings(name=None):
        selected.append(name)
        return config.DOMAINS["수면기록"]

    monkeypatch.setattr(main.config, "설정", fake_settings)
    monkeypatch.setattr(main, "읽기", lambda _path: [])

    main.main(["수면기록"])
    main.main([])

    assert selected == ["수면기록", None]


def test_GUI에_선택한_도메인을_전달한다(monkeypatch):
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


def test_분류_앞뒤_공백을_제거해_같은기록으로_묶는다():
    rows = [
        {"날짜": "2026-01-01", "구분": "평일 ", "시간": "7"},
        {"날짜": "2026-01-02", "구분": "평일", "시간": "6"},
    ]

    kept, _ = main.정제(rows, config.설정())
    grouped = main.집계하기(kept)

    assert set(grouped) == {"평일"}
    assert grouped["평일"]["합계"] == Decimal("13")
