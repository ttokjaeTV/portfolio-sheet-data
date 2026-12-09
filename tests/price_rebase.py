"""네이버 가격 증분 수집의 보정 기준 섞임 방지 점검 (네트워크 없음).  python tests/price_rebase.py"""
import os
import sys
import tempfile

tmp = tempfile.mkdtemp()
os.environ.update(HISTORY_DIR=tmp, SKIP_FRESH="0", FULL="0")   # import 전에 읽는 값
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import build_price_history as h  # noqa: E402

for k in ("kr_etf_daily", "kr_etf", "kr_stock", "us"):        # 평소엔 main() 이 만든다
    os.makedirs(f"{tmp}/{k}")

DAYS = [("20200102", 100.0), ("20200203", 110.0), ("20260504", 120.0), ("20260601", 130.0), ("20260701", 140.0)]
calls = []


def serve(rows, full=None):
    """start 이후만 돌려주는 가짜 candles. full 을 주면 전 기간 요청에만 그 값을 준다."""
    def f(url):
        start = url.split("startDateTime=")[1][:8]
        calls.append(start)
        src = full if full is not None and start == h.EARLIEST else rows
        return [(d, c) for d, c in src if d >= start]
    h.candles = f
    calls.clear()


def closes(code, folder="kr_etf_daily"):
    return [float(v) for _, v in h.read_rows(f"{tmp}/{folder}/{code}.csv")]


def seed(code, rows=DAYS):
    serve(rows)
    assert h.job_kr_etf(code, "20261231")[1] == "ok"
    calls.clear()


# 1) 과거가 다시 보정됨 → 전 기간을 다시 받아 바꾼다
seed("a")
new = [(d, c - 1) for d, c in DAYS]
serve(new)
assert h.job_kr_etf("a", "20261231")[1] == "rebase"
assert calls == ["20260501", h.EARLIEST], calls
assert closes("a") == [c for _, c in new]
assert closes("a", "kr_etf") == [c for _, c in new]          # 월봉도 따라온다

# 2) 저장본 마지막 날만 다름(장중 값) + 새 날 추가 → 증분 그대로
seed("b")
serve(DAYS[:-1] + [("20260701", 141.0), ("20260702", 142.0)])
assert h.job_kr_etf("b", "20261231")[1] == "ok"
assert calls == ["20260501"], calls
assert closes("b") == [100, 110, 120, 130, 141, 142]

# 3) 0.01% 같은 작은 보정도 잡는다
seed("c")
serve([(d, c * 0.9999) for d, c in DAYS])
assert h.job_kr_etf("c", "20261231")[1] == "rebase"

# 4) 전체 응답이 비었거나 짧으면 저장본을 그대로 둔다
for code, full in (("d", []), ("e", [(d, c - 1) for d, c in DAYS[2:]])):
    seed(code)
    serve([(d, c - 1) for d, c in DAYS], full=full)
    try:
        h.job_kr_etf(code, "20261231")
        raise AssertionError("예외가 나야 한다")
    except ValueError:
        pass
    assert closes(code) == [c for _, c in DAYS]

# 5) FULL=1 은 합치지 않고 바꾼다 (새 응답에 없는 옛 날짜가 옛 기준으로 남지 않게)
many = [(f"2021{m:02d}{d:02d}", 100.0) for m in range(1, 13) for d in range(1, 11)]
seed("f", many)
h.FULL = True
serve([r for r in many if r[0] != "20210305"])
assert h.job_kr_etf("f", "20261231")[1] == "ok" and calls == [h.EARLIEST]
assert len(closes("f")) == len(many) - 1
h.FULL = False

# 6) kr_stock(분할)은 다시 받고, us 는 기존처럼 합치기만 한다
for kind, want, first in (("kr_stock", "rebase", 50.0), ("us", "ok", 100.0)):
    serve(DAYS)
    h.job_monthly(kind, "x", "x", "20261231")
    serve([(d, c / 2) for d, c in DAYS])
    assert h.job_monthly(kind, "x", "x", "20261231")[1] == want
    assert closes("x", kind)[0] == first

print("price_rebase ok")
