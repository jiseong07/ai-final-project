# -*- coding: utf-8 -*-
"""기록 CSV를 읽어 분류별로 집계하는 프로그램.

실행
    python main.py
    python main.py 수면기록
    python main.py --gui
    python main.py 수면기록 --gui
"""
import argparse
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import config


def 읽기(경로):
    """CSV 파일을 읽어 사전 목록으로 돌려준다."""
    행들 = []
    with open(경로, encoding="utf-8") as f:
        for 행 in csv.DictReader(f):
            행들.append(행)
    return 행들


def 정제(행들, 설정):
    """쓸 수 없는 행을 걸러 내고 (날짜, 분류, 수치) 목록으로 바꾼다."""
    남김 = []
    버림 = {"수치가 비어 있음": 0, "숫자가 아님": 0, "범위 밖": 0}

    for 행 in 행들:
        분류 = 행[설정["분류열"]].strip()
        원값 = 행[설정["수치열"]]

        if 원값 is None or 원값.strip() == "":
            버림["수치가 비어 있음"] += 1
            continue

        try:
            값 = Decimal(원값)
        except InvalidOperation:
            버림["숫자가 아님"] += 1
            continue

        if not 값.is_finite():
            버림["숫자가 아님"] += 1
            continue

        if 값 < 0 or 값 > 설정["최댓값"]:
            버림["범위 밖"] += 1
            continue

        남김.append((행[설정["날짜열"]], 분류, 값))

    return 남김, 버림


def 집계하기(남김):
    """분류별 합계, 건수, 최댓값을 한 번의 순회로 계산한다."""
    집계 = {}
    for 날짜, 분류, 값 in 남김:
        if 분류 not in 집계:
            집계[분류] = {"합계": Decimal("0"), "건수": 0, "최댓값": 값}

        항목 = 집계[분류]
        항목["합계"] += 값
        항목["건수"] += 1
        if 값 > 항목["최댓값"]:
            항목["최댓값"] = 값
    return 집계


def 분류별_합계_행들(집계):
    """분류별 합계를 내림차순으로 정렬해 행 목록으로 돌려준다."""
    return [
        (분류, 항목["합계"])
        for 분류, 항목 in sorted(
            집계.items(),
            key=lambda 항목: -항목[1]["합계"],
        )
    ]


def CSV_내보내기(집계, 경로):
    """분류별 합계를 UTF-8 CSV 파일로 저장한다."""
    with open(경로, "w", newline="", encoding="utf-8") as 파일:
        writer = csv.writer(파일)
        writer.writerow(("분류", "합계"))
        writer.writerows(분류별_합계_행들(집계))


def 표_찍기(집계, 단위):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    print()
    print("[분류별 합계]")
    for 분류, 합계 in 분류별_합계_행들(집계):
        print("  %-12s %10s %s" % (분류, format(합계, ","), 단위))

    print()
    print("[분류별 건수]")
    for 분류 in sorted(집계, key=lambda k: -집계[k]["건수"]):
        건수 = 집계[분류]["건수"]
        print("  %-12s %10s 건" % (분류, format(건수, ",")))

    print()
    print("[분류별 최댓값]")
    for 분류 in sorted(집계, key=lambda k: -집계[k]["최댓값"]):
        최대 = 집계[분류]["최댓값"]
        print("  %-12s %10s %s" % (분류, format(최대, ","), 단위))

    print()
    if 집계:
        전체합 = sum((항목["합계"] for 항목 in 집계.values()), Decimal("0"))
        전체건수 = sum(항목["건수"] for 항목 in 집계.values())
        print("전체 평균: %.1f %s" % (전체합 / 전체건수, 단위))
    else:
        print("전체 평균: 분석할 행이 없습니다")


def 분석하고_출력하기(남김, 설정, csv_경로=None):
    """수면 기록을 집계하고 결과를 화면에 찍는다."""
    집계 = 집계하기(남김)
    표_찍기(집계, 설정["단위"])
    if csv_경로 is not None:
        CSV_내보내기(집계, csv_경로)


def 기간별_집계(남김, 기간):
    """유효한 기록을 ISO 주간 또는 월간 합계와 평균으로 묶는다."""
    if 기간 not in ("주", "월"):
        raise ValueError("기간은 '주' 또는 '월'이어야 합니다")

    집계 = {}
    for 날짜, 분류, 값 in 남김:
        try:
            날짜값 = date.fromisoformat(날짜)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"날짜는 YYYY-MM-DD 형식이어야 합니다: {날짜!r}"
            ) from exc

        if 날짜값.isoformat() != 날짜:
            raise ValueError(f"날짜는 YYYY-MM-DD 형식이어야 합니다: {날짜!r}")

        if 기간 == "주":
            연도, 주차, _ = 날짜값.isocalendar()
            기간키 = f"{연도}-W{주차:02d}"
        else:
            기간키 = 날짜값.strftime("%Y-%m")

        if 기간키 not in 집계:
            집계[기간키] = {"합계": Decimal("0"), "건수": 0}
        집계[기간키]["합계"] += 값
        집계[기간키]["건수"] += 1

    결과 = []
    for 기간키 in sorted(집계):
        합계 = 집계[기간키]["합계"]
        건수 = 집계[기간키]["건수"]
        결과.append({
            "기간": 기간키,
            "합계": 합계,
            "건수": 건수,
            "평균": 합계 / 건수,
        })
    return 결과


def 화면만들기(root=None, 설정값=None):
    """기간 비교 결과를 보여 주는 Tkinter 창을 만든다."""
    import tkinter as tk
    from tkinter import messagebox, ttk

    if root is None:
        root = tk.Tk()

    try:
        설정 = 설정값 if 설정값 is not None else config.설정()
        데이터_경로 = Path(__file__).resolve().parent / 설정["파일"]
        행들 = 읽기(데이터_경로)
        남김, 버림 = 정제(행들, 설정)
    except (OSError, UnicodeError, csv.Error, KeyError) as exc:
        messagebox.showerror("데이터 불러오기 오류", str(exc), parent=root)
        root.destroy()
        return root

    root.title(f"{설정['이름']} 기간 비교")
    root.geometry("720x460")
    root.minsize(600, 360)

    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)
    ttk.Label(
        frame,
        text=f"{설정['이름']} 기간 비교",
        font=("Segoe UI", 16, "bold"),
    ).pack(anchor="w", pady=(0, 8))

    if 남김:
        평균 = sum((값 for _, _, 값 in 남김), Decimal("0")) / len(남김)
        상태 = (
            f"읽은 행 {len(행들)} · 분석 {len(남김)} · "
            f"버린 행 {sum(버림.values())} · 전체 평균 {평균:.1f} {설정['단위']}"
        )
    else:
        상태 = f"읽은 행 {len(행들)} · 분석할 유효 행이 없습니다"
    ttk.Label(frame, text=상태).pack(anchor="w", pady=(0, 12))

    controls = ttk.Frame(frame)
    controls.pack(fill="x", pady=(0, 8))
    ttk.Label(controls, text="비교 단위").pack(side="left")
    선택값 = tk.StringVar(root, value="주별")
    선택 = ttk.Combobox(
        controls,
        textvariable=선택값,
        values=("주별", "월별"),
        state="readonly",
        width=10,
    )
    선택.pack(side="left", padx=(8, 12))

    표 = ttk.Treeview(
        frame,
        columns=("기간", "합계", "기록 수", "평균"),
        show="headings",
        height=12,
    )
    표.heading("기간", text="기간")
    표.heading("합계", text=f"합계 ({설정['단위']})")
    표.heading("기록 수", text="기록 수")
    표.heading("평균", text=f"평균 ({설정['단위']})")
    표.column("기간", width=160, anchor="center")
    표.column("합계", width=150, anchor="e")
    표.column("기록 수", width=120, anchor="e")
    표.column("평균", width=150, anchor="e")
    표.pack(fill="both", expand=True)

    def 비교표갱신(_event=None):
        단위 = "주" if 선택값.get() == "주별" else "월"
        try:
            결과 = 기간별_집계(남김, 단위)
        except ValueError as exc:
            messagebox.showerror("기간 비교 오류", str(exc), parent=root)
            return

        for item in 표.get_children():
            표.delete(item)
        for 항목 in 결과:
            표.insert(
                "",
                "end",
                values=(
                    항목["기간"],
                    format(항목["합계"], ","),
                    항목["건수"],
                    format(항목["평균"].quantize(Decimal("0.1")), ","),
                ),
            )

    ttk.Button(controls, text="비교", command=비교표갱신).pack(side="left")
    선택.bind("<<ComboboxSelected>>", 비교표갱신)
    비교표갱신()
    return root


def main(argv=None):
    parser = argparse.ArgumentParser(description="기록 CSV를 분류별로 분석합니다.")
    parser.add_argument(
        "도메인",
        nargs="?",
        choices=tuple(config.DOMAINS),
        help="분석할 도메인 이름 (생략하면 config.py의 기본값)",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="기간 비교용 그래픽 화면을 엽니다",
    )
    parser.add_argument(
        "--export-csv",
        metavar="PATH",
        help="분류별 합계를 CSV 파일로 저장합니다",
    )
    arguments = parser.parse_args(argv)
    설정 = config.설정(arguments.도메인)

    if arguments.gui:
        if arguments.export_csv is not None:
            parser.error("--export-csv는 --gui와 함께 사용할 수 없습니다")
        화면만들기(설정값=설정).mainloop()
        return

    print("=== %s 분석 ===" % 설정["이름"])

    데이터_경로 = Path(__file__).resolve().parent / 설정["파일"]
    행들 = 읽기(데이터_경로)
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    분석하고_출력하기(남김, 설정, arguments.export_csv)


if __name__ == "__main__":
    main()
