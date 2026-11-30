"""??μ냼??8媛??듭떖 ?뚯씪???쒕?濡??ㅼ뼱媛붾뒗吏 ??踰덉뿉 寃?ы빀?덈떎.

    python check_files.py

?뚯씪???ㅻ컮?뚭굅???ㅻⅨ ?뚯씪 ?댁슜???ㅼ뼱媛? 以꾩씠 ?섎━硫??≪븘?낅땲??
"""

from __future__ import annotations

import sys
from pathlib import Path

SPEC = {
    "app.py": (3755, ['import streamlit as st', 'with st.sidebar:', 'from data_collector import fetch_data'], []),
    "charts.py": (2329, ['SIGNAL_OPTIONS = (', 'def make_chart_png('], []),
    "analysis_engine.py": (3059, ['def analyze_frame(', 'identify_weekly_ma5_signals'], ['import streamlit as st']),
    "data_collector.py": (774, ['def fetch_data(', 'from pykrx import stock'], ['def analyze_frame(']),
    "notifier.py": (522, ['class TelegramNotifier'], []),
    "result_store.py": (767, ['SNAPSHOT_VERSION'], []),
    "stock_groups.py": (391, ['def load_stock_groups('], []),
    "per_status.py": (235, ['def build_per_status('], []),
}


def main():
    failures = 0

    for name, (expected, must, must_not) in SPEC.items():
        path = Path(name)

        if not path.is_file():
            print(f"[?놁쓬] {name}")
            failures += 1
            continue

        raw = path.read_bytes()
        text = raw.decode("utf-8-sig").replace("\ufeff", "")
        lines_count = len(text.splitlines())
        problems = []

        if raw[:3] == b"\xef\xbb\xbf":
            problems.append("1??BOM ??UTF-8(BOM ?놁쓬)?쇰줈 ???)
        if lines_count != expected:
            problems.append(f"以???{lines_count} (?뺤긽 {expected})")
        for needle in must:
            if needle not in text:
                problems.append(f"?꾩닔 肄붾뱶 ?놁쓬: {needle!r}")
        for needle in must_not:
            if needle in text:
                problems.append(f"?덉쑝硫????섎뒗 肄붾뱶: {needle!r}")

        if problems:
            failures += 1
            print(f"[臾몄젣] {name} ??{lines_count}以?)
            for item in problems:
                print(f"   쨌 {item}")
        else:
            print(f"[?뺤긽] {name} ??{lines_count}以?)

    print()
    if failures:
        print(f"??臾몄젣 {failures}嫄? ?대떦 ?뚯씪??Ctrl+A ??Delete ???ㅼ떆 ?ｌ쑝?몄슂.")
        return 1

    print("??紐⑤몢 ?뺤긽?낅땲?? ?ㅻ쪟媛 怨꾩냽?섎㈃ Manage app ??Reboot ?섏꽭??")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
