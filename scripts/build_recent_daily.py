"""최근 일봉(달력일 약 60일) — 백테스트 계산기가 '이번 달·최근 흐름'을 일 단위로 그릴 때 쓴다.

  python scripts/build_recent_daily.py kr_stock    # data/kr_stocks.csv 전 종목 (네이버 국내 일봉)
  python scripts/build_recent_daily.py us          # us_universe.csv 종목 (네이버 해외 일봉). 유니버스 파일이 없으면 먼저 만든다
  python scripts/build_recent_daily.py universe    # 미국 유니버스 다시 계산 (매주): 하루 거래대금(달러) 상위 2,000

출력  {ROOT}/recent_daily/kr_stock/{코드}.csv · {ROOT}/recent_daily/us/{티커}.csv   (날짜,종가)
      {ROOT}/recent_daily/us_universe.csv                                       (티커,순위,거래대금)

★ 매번 최근 창을 통째로 다시 받아 '바꾼다'(예전 행과 합치지 않는다). 분할·병합 뒤 네이버가 과거 값을
  소급 조정하면 그대로 따라가게 하려는 것. 받기 실패·빈 응답이면 예전 파일을 그대로 둔다.
★ 창의 끝은 '오늘'이 아니라 받은 마지막 거래일이다 — 주말·휴일에 다시 돌려도 파일이 안 바뀐다.
★ 수정시각으로 건너뛰지 않는다(Actions 는 매번 새로 받아 파일 시각이 전부 오늘이다 — SKIP_FRESH 사고).
★ 네이버만 쓴다. KRX 는 부르지 않는다(2026-11-20 IP 차단 사고).
환경변수: HISTORY_DIR(기본 data/history) FETCH_WORKERS(3) FETCH_SLEEP(0.25) LIMIT(시험용, 0=전부)
"""
import csv
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta

from build_price_history import (DOM, FOR, KST, ROOT, SLEEP, WORKERS, LIMIT,
                                 candles, fmt, read_rows, safe, write_rows)
import build_us_prices as usp

OUT = f"{ROOT}/recent_daily"
UNIV = f"{OUT}/us_universe.csv"
DAYS = 60            # 남기는 달력일 (마지막 거래일 기준)
FETCH_DAYS = 75      # 받는 범위 — 연휴가 껴도 60일을 채우게 조금 넉넉히
TOP = 2000
MIN_VALID = 1800     # 거래대금이 이만큼도 안 오면 네이버 이상으로 보고 예전 유니버스를 둔다
ABORT_STREAK = 25    # 연속 실패가 이만큼이면 남은 종목을 부르지 않는다 (차단 의심 — 더 두드리지 않기)


def window(rows, days=DAYS):
    """[(YYYYMMDD, close)] → [(YYYY-MM-DD, '종가')]: 마지막 거래일에서 days 일 안쪽만."""
    if not rows:
        return []
    rows = sorted(dict(rows).items())      # 같은 날짜가 두 번 오면 뒤의 값
    last = datetime.strptime(rows[-1][0], "%Y%m%d").date()
    cut = (last - timedelta(days=days)).strftime("%Y%m%d")
    return [(f"{d[:4]}-{d[4:6]}-{d[6:]}", fmt(c)) for d, c in rows if d >= cut]


def write_if_changed(path, rows):
    if [list(r) for r in read_rows(path)] == [list(r) for r in rows]:
        return False
    write_rows(path, ["날짜", "종가"], rows)
    return True


# ── 유니버스 ──────────────────────────────────────────────

def us_candidates():
    """us_prices.csv 의 티커 중 us_symbols.json 에 reutersCode 가 있는 것 → {rc: 티커}"""
    sym = json.load(open("data/us_symbols.json", encoding="utf-8"))
    with open("data/us_prices.csv", encoding="utf-8") as f:
        live = [r["티커"] for r in csv.DictReader(f)]
    out = {}
    for t in live:
        rc = (sym.get(t) or {}).get("rc")
        if rc and rc not in out:
            out[rc] = t
    return out


def _value_batch(chunk):
    time.sleep(SLEEP)
    for i in range(3):
        try:
            data = usp.get_json(usp.PRICE_URL + ",".join(chunk))
            return {d["reutersCode"]: d.get("accumulatedTradingValueRaw")
                    for d in data.get("datas", []) if d.get("reutersCode")}
        except Exception as e:
            last = e
            time.sleep(1.5 * (i + 1))
    print(f"  [warn] 거래대금 배치 실패: {type(last).__name__}", file=sys.stderr)
    return {}


def rank_top(values, rc2t, top=TOP):
    """{rc: 거래대금 문자열} → [(티커, 순위, 거래대금)] 거래대금 큰 순, 0·빈 값 제외"""
    vals = []
    for rc, v in values.items():
        try:
            v = float(str(v).replace(",", ""))
        except (TypeError, ValueError):
            continue
        if v > 0 and rc in rc2t:
            vals.append((v, rc2t[rc]))
    vals.sort(key=lambda x: (-x[0], x[1]))
    return [(t, i, f"{v:.0f}") for i, (v, t) in enumerate(vals[:top], 1)]


def build_universe():
    rc2t = us_candidates()
    rcs = list(rc2t)
    chunks = [rcs[i:i + usp.BATCH_SIZE] for i in range(0, len(rcs), usp.BATCH_SIZE)]
    t0, values = time.time(), {}
    with ThreadPoolExecutor(WORKERS) as ex:
        for res in ex.map(_value_batch, chunks):
            values.update(res)
    top = rank_top(values, rc2t)
    valid = sum(1 for v in values.values() if v not in (None, "", "0"))
    print(f"유니버스: 후보 {len(rcs)} · 배치 {len(chunks)} · 거래대금 있음 {valid} · {time.time()-t0:.0f}s",
          file=sys.stderr)
    if len(top) < MIN_VALID:
        print(f"  ★ 거래대금 {len(top)}개뿐 — 예전 유니버스를 그대로 둔다", file=sys.stderr)
        return os.path.exists(UNIV)
    os.makedirs(OUT, exist_ok=True)
    tmp = UNIV + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["티커", "순위", "거래대금"])
        w.writerows(top)
    os.replace(tmp, UNIV)
    return True


def universe(kind):
    if kind == "kr_stock":
        with open("data/kr_stocks.csv", encoding="utf-8") as f:
            return [(r["종목코드"], r["종목코드"]) for r in csv.DictReader(f)]
    if not os.path.exists(UNIV) and not build_universe():
        raise SystemExit("미국 유니버스를 만들지 못했다")
    sym = json.load(open("data/us_symbols.json", encoding="utf-8"))
    with open(UNIV, encoding="utf-8") as f:
        ticks = [r["티커"] for r in csv.DictReader(f)]
    return [(t, sym[t]["rc"]) for t in ticks if (sym.get(t) or {}).get("rc")]


# ── 일봉 ──────────────────────────────────────────────

def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("kr_stock", "us", "universe"):
        raise SystemExit(__doc__)
    kind = sys.argv[1]
    if kind == "universe":
        sys.exit(0 if build_universe() else 1)

    items = universe(kind)
    todo = items[:LIMIT] if LIMIT else items
    folder = f"{OUT}/{kind}"
    os.makedirs(folder, exist_ok=True)
    today = datetime.now(KST).date()
    start = (today - timedelta(days=FETCH_DAYS)).strftime("%Y%m%d")
    end = (today + timedelta(days=1)).strftime("%Y%m%d")
    base = DOM if kind == "kr_stock" else FOR
    print(f"{kind}: 전체 {len(items)} · 이번 {len(todo)} · {start}~{end}", file=sys.stderr)

    lock, streak = threading.Lock(), [0]
    stat = {"ok": 0, "same": 0, "empty": 0, "fail": 0, "abort": 0}
    fails, t0 = [], time.time()

    def run(it):
        code, rc = it
        if streak[0] >= ABORT_STREAK:
            return "abort"
        time.sleep(SLEEP)
        try:
            rows = window(candles(base.format(rc, "day", start, end)))
        except Exception:
            with lock:
                streak[0] += 1
            raise
        with lock:
            streak[0] = 0
        if not rows:
            return "empty"                 # 예전 파일을 둔다
        return "ok" if write_if_changed(f"{folder}/{safe(code)}.csv", rows) else "same"

    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(run, it): it[0] for it in todo}
        for i, fu in enumerate(as_completed(futs), 1):
            try:
                st = fu.result()
            except Exception as e:
                st = "fail"
                fails.append(f"{futs[fu]}:{type(e).__name__}")
            stat[st] += 1
            if i % 500 == 0:
                print(f"  {i}/{len(todo)} {stat} {time.time()-t0:.0f}s", file=sys.stderr)

    print(f"완료 {kind}: {stat} {time.time()-t0:.0f}s", file=sys.stderr)
    if fails:
        print(f"  실패 {len(fails)}: {' '.join(fails[:30])}", file=sys.stderr)
    if stat["abort"]:
        print(f"  ★ 연속 실패 {ABORT_STREAK}회 — 차단 의심으로 {stat['abort']}종목은 부르지 않았다", file=sys.stderr)

    # 유니버스에서 빠진 종목 파일은 지운다(낡은 창이 남아 최신처럼 보이지 않게). 시험 실행·적은 유니버스면 안 지운다
    if not LIMIT and len(items) >= 1000:
        keep = {safe(c) + ".csv" for c, _ in items}
        gone = [f for f in os.listdir(folder) if f.endswith(".csv") and f not in keep]
        for f in gone:
            os.remove(f"{folder}/{f}")
        if gone:
            print(f"  유니버스에서 빠진 {len(gone)}개 삭제: {' '.join(gone[:20])}", file=sys.stderr)

    good = stat["ok"] + stat["same"]
    if todo and good < len(todo) * 0.5:   # 절반도 못 받았으면 실패로 (예전 파일은 그대로 남아 있다)
        sys.exit(1)


if __name__ == "__main__":
    main()
