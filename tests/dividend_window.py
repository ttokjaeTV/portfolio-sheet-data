"""개별주 결산배당 '최근 1년' 창 점검 (네트워크 없음).  python tests/dividend_window.py"""
import os
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_dividends as bd  # noqa: E402
from build_dividends import stock_window  # noqa: E402


def dates(today, *rows):
    by, _ = stock_window([{"code": "A", "date": d, "amt": a} for d, a in rows], today)
    return sorted(r["date"] for r in by.get("A", []))


# 올해분이 아직 없거나 금액 미정(0)이면 작년 12월분 유지
assert dates(date(2027, 1, 22), ("20251231", 100)) == ["20251231"]
assert dates(date(2027, 2, 5), ("20251231", 100), ("20261231", 0)) == ["20251231"]
# 올해분(12월, 또는 이듬해 3월로 옮긴 기준일)이 정해지면 작년분은 빠진다 — 두 번 더하지 않는다
assert dates(date(2027, 1, 1), ("20251231", 100), ("20261231", 120)) == ["20261231"]
assert dates(date(2027, 4, 2), ("20251231", 100), ("20270331", 120)) == ["20270331"]
# 분기배당: 4분기 금액이 나오기 전까지 4회 유지
assert len(dates(date(2027, 1, 8), ("20251231", 1), ("20260331", 1),
                 ("20260630", 1), ("20260930", 1))) == 4
# 상한 470일, 그리고 12월이 아닌 회차는 365일 그대로
assert dates(date(2027, 4, 16), ("20251231", 100)) == []
assert dates(date(2027, 1, 1), ("20250930", 100)) == []
# 365일 전 당일은 창 밖 — 2027-12-31(금) 갱신에서 2026-12-31 분과 2027-12-31 분을 같이 세지 않는다
assert dates(date(2027, 12, 31), ("20261231", 100), ("20271231", 120)) == ["20271231"]
# 올해분이 아직 없거나 금액 미정이면 당일에도 작년 12월분 유지
assert dates(date(2027, 12, 31), ("20261231", 100)) == ["20261231"]
assert dates(date(2027, 12, 31), ("20261231", 100), ("20271231", 0)) == ["20261231"]
# 수집 범위는 470일 유지 + 특별배당 비교 460일을 덮어야 한다
assert bd.LOOKBACK_DAYS >= 470 + 460

# ETF 창도 같다: 월분배는 365일 전 당일 회차를 빼야 12회
bd.seibro_incremental = lambda *a: [
    {"code": "E", "date": d, "amt": 10, "pay": "", "kind": "이익분배"}
    for d in ["20261230"] + [f"2027{m:02d}28" for m in range(1, 12)] + ["20271230"]]
bd.append_history = lambda recs: None
bd.load_prices = lambda: {}
bd.tracker_tax = lambda today: {}
assert bd.build_etf(date(2027, 12, 30))["E"][5] == 12


# 월말 기준일이 영업일에 밀려 1년 전 회차와 364일 이하여도 13회가 되지 않는다
def etf(today, days, *extra):
    recs = [(d, 10, "이익분배") for d in days] + list(extra)
    bd.seibro_incremental = lambda *a: [
        {"code": "E", "date": d, "amt": a, "pay": "", "kind": k} for d, a, k in recs]
    return bd.build_etf(today)["E"]


def every(step, n, last=date(2027, 1, 29)):
    return [(last - timedelta(days=step * i)).strftime("%Y%m%d") for i in range(n)]


M = ["20260130", "20260227", "20260331", "20260430", "20260529", "20260630", "20260731",
     "20260831", "20260930", "20261030", "20261130", "20261230", "20270129", "20270226"]
assert etf(date(2026, 1, 30), ["20250131", "20250228", "20250331", "20250430", "20250530",
                               "20250630", "20250731", "20250829", "20250930", "20251031",
                               "20251128", "20251230", "20260130"])[5] == 12
assert etf(date(2027, 1, 28), M[:12])[5] == 12          # 새 회차 전날: 1년 전 회차 유지
assert etf(date(2027, 1, 29), M[:13])[5] == 12
assert etf(date(2027, 2, 26), M[:14])[5] == 12
# 월 2회·주배당·분기·연 1회
half = [d for m in M[:13] for d in (m[:6] + "15", m)][1:]         # 2026-01-30 ~ 2027-01-29, 25회
assert etf(date(2027, 1, 29), half)[5] == 24
assert etf(date(2027, 1, 15), half[:-1])[5] == 24             # 간격 350일은 안 뺀다
assert etf(date(2027, 1, 29), every(7, 53))[5] == 52
assert etf(date(2027, 1, 29), every(7, 52))[5] == 52
assert etf(date(2027, 1, 29), M[:13:3])[5] == 4
assert etf(date(2027, 1, 29), ["20260130", "20270129"])[5] == 1
# 중간에 낀 특별분배는 세고, 특별 표시도 남는다
row = etf(date(2027, 1, 29), M[:13], ("20260715", 100, "이익분배"))
assert row[5] == 13 and row[14]
# 청산분배는 세지 않고, '최신 회차' 로도 쓰지 않는다
assert etf(date(2027, 1, 28), M[:12], ("20270127", 12000, "청산분배"))[5] == 12
print("OK")
