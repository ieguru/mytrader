"""app.py / charts.py / analysis_engine.py 가 올바르게 들어갔는지 검사합니다.

Streamlit Cloud는 오류 원문을 가리므로, 이 스크립트를 저장소 루트에서
직접 실행하면 '진짜' 오류 메시지를 볼 수 있습니다.

사용
    python check_files.py
"""

from __future__ import annotations

import subprocess
import sys
import traceback
from pathlib import Path

# (파일, 정상 줄 수, 반드시 있어야 하는 문구, 절대 있으면 안 되는 문구)
SPEC = {
    "app.py": (
        3755,
        [
            "import streamlit as st",
            "with st.sidebar:",
            "def render_stock_result(",
            "def render_chart_signal_selector(",
            "from analysis_engine import analyze_frame, recent_signals",
        ],
        [],
    ),
    "charts.py": (
        2329,
        [
            "SIGNAL_OPTIONS = (",
            "def make_chart_png(",
            "Weekly_MA5_Buy",
            "def plot_signals(",
        ],
        ["import streamlit as st"],
    ),
    "analysis_engine.py": (
        2909,
        [
            "import numpy as np",
            "def analyze_frame(",
            "def recent_signals(",
            "identify_weekly_ma5_signals",
        ],
        ["import streamlit as st", "SIGNAL_OPTIONS = (", "def make_chart_png("],
    ),
}

# 파일이 서로 뒤바뀌었는지 판별하는 표식
FINGERPRINTS = {
    "app.py": ["with st.sidebar:", "st.session_state"],
    "charts.py": ["def plot_signals(", "SIGNAL_OPTIONS = ("],
    "analysis_engine.py": ["def analyze_frame(", "def add_moving_average("],
}


def read(path):
    raw = path.read_bytes()
    bom = raw[:3] == b"\xef\xbb\xbf"
    text = raw.decode("utf-8-sig").replace("\ufeff", "")
    return raw, text, bom


def main():
    failures = 0

    print("=" * 72)
    print("1) 파일 상태 검사")
    print("=" * 72)

    for name, (expected_lines, must, must_not) in SPEC.items():
        path = Path(name)

        if not path.is_file():
            print(f"[없음] {name}")
            failures += 1
            continue

        raw, text, bom = read(path)
        lines = len(text.splitlines())
        problems = []

        if bom:
            problems.append("1행에 BOM(U+FEFF)이 있음 → UTF-8(BOM 없음)으로 저장")
        if abs(lines - expected_lines) > 0: 
            problems.append(f"줄 수 {lines} (정상 {expected_lines})")
        for needle in must:
            if needle not in text:
                problems.append(f"필수 코드 없음: {needle!r}")
        for needle in must_not:
            if needle in text:
                problems.append(f"있으면 안 되는 코드: {needle!r}")

        # 다른 파일 내용이 섞였는지
        for other, marks in FINGERPRINTS.items():
            if other == name:
                continue
            hits = [m for m in marks if m in text]
            if len(hits) == len(marks):
                problems.append(f"{other} 내용이 이 파일에 들어갔습니다")

        first = text.splitlines()[0][:60] if text.splitlines() else "(빈 파일)"

        if problems:
            failures += 1
            print(f"\n[문제] {name} — {lines}줄, BOM={bom}")
            print(f"  1행: {first}")
            for item in problems:
                print(f"  · {item}")
        else:
            print(f"[정상] {name} — {lines}줄")

    print()
    print("=" * 72)
    print("2) analysis_engine 실제 import 시도 (원문 오류 확인)")
    print("=" * 72)

    result = subprocess.run(
        [sys.executable, "-c", "import analysis_engine; print('import OK')"],
        capture_output=True,
        text=True,
    )

    if result.returncode == 0:
        print(result.stdout.strip())
    else:
        print("실패 — 아래가 Streamlit이 가린 원문입니다.\n")
        print(result.stderr.strip())

    print()
    print("=" * 72)
    print("3) app.py 구문 검사")
    print("=" * 72)

    for name in ("app.py", "charts.py", "analysis_engine.py"):
        if not Path(name).is_file():
            continue
        try:
            compile(Path(name).read_text(encoding="utf-8-sig"), name, "exec")
            print(f"[정상] {name} 구문 OK")
        except SyntaxError as error:
            failures += 1
            print(f"[오류] {name} {error.lineno}행: {error.msg}")
        except Exception:
            failures += 1
            print(f"[오류] {name}")
            print(traceback.format_exc())

    print()
    if failures:
        print(f"→ 문제 {failures}건. 위 안내대로 해당 파일을 'Ctrl+A → Delete' 후 다시 붙여넣으세요.")
        return 1

    print("→ 세 파일 모두 정상입니다. 그래도 오류가 나면 Streamlit Cloud에서 Manage app → Reboot 하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
