#!/usr/bin/env python3
"""
CNN 공포·탐욕 지수(Fear & Greed Index) → data/fear_greed.csv

CNN 비공식 데이터 주소를 쓴다. 브라우저 User-Agent·Referer 가 없으면 418("You're a bot")로 막힌다.
참고용 부가 정보라 실패해도 기존 CSV를 그대로 두고 종료 코드 0으로 끝낸다(시세 갱신을 막지 않는다).

출력: data/fear_greed.csv
  이름,값,등급,전일,1주전,1개월전,1년전,기준시각
"""

import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

URL = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
OUT_PATH = os.environ.get("FEAR_GREED_PATH", "data/fear_greed.csv")
HIST_PATH = os.environ.get("FEAR_GREED_HIST_PATH", "data/fear_greed_history.csv")
KST = timezone(timedelta(hours=9))
HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Referer": "https://edition.cnn.com/",
    "Origin": "https://edition.cnn.com",
    "Accept": "application/json",
}
RATING_KO = {
    "extreme fear": "극단적 공포",
    "fear": "공포",
    "neutral": "중립",
    "greed": "탐욕",
    "extreme greed": "극단적 탐욕",
}


def r1(v):
    try:
        return f"{float(v):.1f}"
    except (TypeError, ValueError):
        return ""


def main():
    try:
        req = urllib.request.Request(URL, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = json.loads(r.read().decode("utf-8"))
        fg = raw["fear_and_greed"]
        hist = (raw.get("fear_and_greed_historical") or {}).get("data") or []
        score = float(fg["score"])
        if not 0 <= score <= 100:
            raise ValueError(f"범위 밖 점수 {score}")
    except Exception as exc:
        print(f"  [warn] 공포·탐욕 지수 실패 — 기존 파일 유지: {exc}", file=sys.stderr)
        return

    stamp = ""
    try:
        ts = datetime.fromisoformat(str(fg.get("timestamp")).replace("Z", "+00:00"))
        stamp = ts.astimezone(KST).strftime("%Y-%m-%d %H:%M")
    except Exception:
        stamp = datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    rating = RATING_KO.get(str(fg.get("rating", "")).lower(), str(fg.get("rating", "")))
    row = ["CNN 공포탐욕", r1(score), rating, r1(fg.get("previous_close")),
           r1(fg.get("previous_1_week")), r1(fg.get("previous_1_month")),
           r1(fg.get("previous_1_year")), stamp]

    os.makedirs(os.path.dirname(OUT_PATH) or ".", exist_ok=True)
    with open(OUT_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["이름", "값", "등급", "전일", "1주전", "1개월전", "1년전", "기준시각"])
        w.writerow(row)
    print(f"완료: {OUT_PATH} — {row[1]} {row[2]} (기준 {stamp})", file=sys.stderr)

    # 일별 이력(첫 화면 1개월 추이선용). CNN 이 주는 약 1년치를 날짜별 마지막 값으로 정리한다.
    try:
        by_day = {}
        for p in hist:
            d = datetime.fromtimestamp(float(p["x"]) / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
            by_day[d] = r1(p["y"])
        if len(by_day) >= 5:
            with open(HIST_PATH, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["날짜", "값"])
                for d in sorted(by_day):
                    w.writerow([d, by_day[d]])
            print(f"완료: {HIST_PATH} ({len(by_day)}일)", file=sys.stderr)
    except Exception as exc:
        print(f"  [warn] 공포·탐욕 이력 실패 — 기존 파일 유지: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
