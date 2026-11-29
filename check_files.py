"""저장소의 8개 핵심 파일이 제대로 들어갔는지 한 번에 검사합니다.

    python check_files.py

파일이 뒤바뀌거나(다른 파일 내용이 들어감) 줄이 잘리면 잡아냅니다.
"""

from __future__ import annotations

import sys
from pathlib import Path

SPEC = {
    "app.py": (3755, ['import streamlit as st', 'with st.sidebar:', 'from data_collector import fetch_data'], []),
    "charts.py": (2329, ['SIGNAL_OPTIONS = (', 'def make_chart_png('], []),
    "analysis_engine.py": (2970, ['def analyze_frame(', 'identify_weekly_ma5_signals'], ['import streamlit as st']),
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
            print(f"[없음] {name}")
            failures += 1
            continue

        raw = path.read_bytes()
        text = raw.decode("utf-8-sig").replace("\ufeff", "")
        lines_count = len(text.splitlines())
        problems = []

        if raw[:3] == b"\xef\xbb\xbf":
            problems.append("1행 BOM → UTF-8(BOM 없음)으로 저장")
        if lines_count != expected:
            problems.append(f"줄 수 {lines_count} (정상 {expected})")
        for needle in must:
            if needle not in text:
                problems.append(f"필수 코드 없음: {needle!r}")
        for needle in must_not:
            if needle in text:
                problems.append(f"있으면 안 되는 코드: {needle!r}")

        if problems:
            failures += 1
            print(f"[문제] {name} — {lines_count}줄")
            for item in problems:
                print(f"   · {item}")
        else:
            print(f"[정상] {name} — {lines_count}줄")

    print()
    if failures:
        print(f"→ 문제 {failures}건. 해당 파일을 Ctrl+A → Delete 후 다시 넣으세요.")
        return 1

    print("→ 모두 정상입니다. 오류가 계속되면 Manage app → Reboot 하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
