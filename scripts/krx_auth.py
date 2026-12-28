#!/usr/bin/env python3
"""pykrx 를 로그인 없이 쓰도록 준비한다.

KRX(data.krx.co.kr)는 2026-12-25 로그인을 폐지하고 무료 회원정보를 파기했다.
KRX_ID / KRX_PW 가 남아 있으면 pykrx 가 요청마다 없는 계정으로 로그인을 다시
시도하므로(요청 3회 추가, ID 를 stdout 에 찍음) 이 프로세스에서만 지운다.
★ pykrx 를 import 하기 **전에** ensure() 또는 login() 을 부른다.
"""
import contextlib
import io
import os
import sys


def ensure(verbose=True):
    """남은 KRX_ID / KRX_PW 를 이 프로세스에서만 지운다. 항상 True."""
    os.environ.pop("KRX_ID", None)
    os.environ.pop("KRX_PW", None)
    return True


def login(verbose=True):
    """pykrx 를 쓸 수 있으면 True. 로그인은 하지 않는다."""
    ensure()
    try:
        # 계정이 없으면 import 때 'KRX 로그인 실패' 안내를 찍으므로 버린다.
        with contextlib.redirect_stdout(io.StringIO()):
            import pykrx.website.comm.auth  # noqa: F401
    except ImportError:
        if verbose:
            print("pykrx 가 없습니다. pip install pykrx", file=sys.stderr)
        return False
    return True


if __name__ == "__main__":
    ok = login()
    assert "KRX_ID" not in os.environ and "KRX_PW" not in os.environ
    sys.exit(0 if ok else 1)
