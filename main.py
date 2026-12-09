# -*- coding: utf-8 -*-
"""기록 CSV를 읽어 분류별로 집계하는 프로그램.

실행
    python main.py
"""
import csv
from decimal import Decimal, InvalidOperation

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
        분류 = 행[설정["분류열"]]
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


def 분석하고_출력하기(남김, 설정):
    """분류별 합계 · 건수 · 최댓값과 전체 평균을 화면에 찍는다."""
    단위 = 설정["단위"]
    집계 = 집계하기(남김)

    print()
    print("[분류별 합계]")
    for 분류 in sorted(집계, key=lambda k: -집계[k]["합계"]):
        합계 = 집계[분류]["합계"]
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


def main():
    설정 = config.설정()
    print("=== %s 분석 ===" % 설정["이름"])

    행들 = 읽기(설정["파일"])
    print("읽은 행 수: %d" % len(행들))

    남김, 버림 = 정제(행들, 설정)
    print("분석할 행 수: %d" % len(남김))
    print("버린 행 수: %d  (%s)" % (
        sum(버림.values()),
        " · ".join("%s %d" % (k, v) for k, v in 버림.items())))

    분석하고_출력하기(남김, 설정)


if __name__ == "__main__":
    main()
