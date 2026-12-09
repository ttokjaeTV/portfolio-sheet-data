"""네이버 가격 증분 수집의 보정 기준 섞임 방지 점검 (네트워크 없음).  python tests/price_rebase.py"""
import contextlib
import io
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

# 3) 0.01% 보정도 잡는다
seed("c")
serve([(d, c * 0.9999) for d, c in DAYS])
assert h.job_kr_etf("c", "20261231")[1] == "rebase" and closes("c")[0] == 99.99


def short(code, full, rows=DAYS):
    """보정 감지 뒤 전 기간 응답이 full 일 때 → 저장본이 그대로면 True"""
    seed(code, rows)
    serve([(d, c / 5) for d, c in rows], full=full)
    try:
        h.job_kr_etf(code, "20261231")
    except h.ShortResponse:
        return closes(code) == [c for _, c in rows]
    return False


# 4) 전 기간 응답이 비었거나 앞·끝이 잘렸으면 저장본을 그대로 둔다
MANY = [(f"{y}{m:02d}{d:02d}", 100.0) for y in (2024, 2025) for m in range(1, 13) for d in range(1, 11)]  # 240행
assert short("d", [])
assert short("e", MANY[3:], MANY)            # 앞 3행 빠짐 (240행의 허용치는 2)
assert short("e2", MANY[:-2], MANY)          # 끝 2행 잘림 (빠짐 수는 허용 안이어도)
long = [(f"{y}{m:02d}{d:02d}", 100.0) for y in range(2015, 2025) for m in range(1, 13) for d in range(1, 21)]
assert short("e3", long[:100] + long[111:], long)   # 2,400행이어도 11행이 빠지면 거절(상한 10)

# 5) FULL=1 은 합치지 않고 바꾼다. 짧은 파일도 옛 행 한 개 차이는 받아들인다(영구 실패 방지)
h.FULL = True
for code, gone in (("f", "20200102"), ("g", "20200203")):          # 첫 행 · 중간 행
    h.FULL = False
    seed(code)
    h.FULL = True
    serve([r for r in DAYS if r[0] != gone])
    assert h.job_kr_etf(code, "20261231")[1] == "ok" and calls == [h.EARLIEST]
    assert len(closes(code)) == len(DAYS) - 1
h.FULL = False

# 6) kr_stock 은 작은 차이도 다시 받고, us 는 기존처럼 합치기만 한다
for kind, want, first in (("kr_stock", "rebase", 99.99), ("us", "ok", 100.0)):
    serve(DAYS)
    h.job_monthly(kind, "x", "x", "20261231")
    serve([(d, c * 0.9999) for d, c in DAYS])
    assert h.job_monthly(kind, "x", "x", "20261231")[1] == want
    assert closes("x", kind)[0] == first

# 7) main(): 짧은 응답 종목이 하나라도 있으면(절반을 넘지 않아도) 경고를 찍고 exit 1
seed("ok1")
seed("ok2")
h.universe = lambda kind: [("ok1", "ok1"), ("ok2", "ok2"), ("d", "d")]     # 3종목 중 d 하나만 짧은 응답
h.SLEEP = 0
sys.argv = ["x", "kr_etf"]


def mixed(url):
    start = url.split("startDateTime=")[1][:8]
    if "/item/d/" in url:                       # d: 보정이 바뀌었는데 전 기간 응답이 비어 있다
        return [] if start == h.EARLIEST else [(x, c / 50) for x, c in DAYS if x >= start]
    return [(x, c) for x, c in DAYS if x >= start]


h.candles = mixed
out = io.StringIO()
try:
    with contextlib.redirect_stdout(out):
        h.main()
    raise AssertionError("exit 1 이어야 한다")
except SystemExit as e:
    assert e.code == 1 and "::warning::" in out.getvalue()

print("price_rebase ok")
