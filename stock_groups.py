# stock_groups.py
"""
stocks.txt(洹몃９蹂?醫낅ぉ 紐⑸줉)???쎄린쨌?몄쭛???대떦?⑸땲??

?뚯씪 ?뺤떇
    # 二쇱꽍
    [洹몃９紐?
    醫낅ぉ紐?醫낅ぉ肄붾뱶

?먯튃
- 洹몃９ ?섎굹瑜???ν븷 ??洹?[?뱀뀡]留?援먯껜?섍퀬 ?섎㉧吏 洹몃９쨌二쇱꽍? 洹몃?濡??〓땲??
- 洹몃９ 釉붾줉 ?쒖꽌 蹂寃쎌? 洹몃９ 吏묓빀??洹몃?濡쒖씪 ?뚮쭔 ?섑뻾?⑸땲??
- ???뚮뒗 ?꾩떆 ?뚯씪??湲곕줉 ??援먯껜?섏뿬, 以묎컙 ?ㅽ뙣?먮룄 ?먮낯???⑥뒿?덈떎.
"""

from __future__ import annotations

import os
import re
import uuid
from html import escape
from pathlib import Path

DEFAULT_STOCKS_FILE = Path(__file__).resolve().parent / "stocks.txt"

import streamlit as st


def load_stock_groups(path):
    """
    stocks.txt ?뺤떇:

    [諛섎룄泥?
    ?쇱꽦?꾩옄,005930
    SK?섏씠?됱뒪,000660

    [?먮룞李?
    ?꾨?李?005380
    """
    if not path.is_file():
        raise FileNotFoundError(
            f"?깅줉 醫낅ぉ ?뚯씪??李얠쓣 ???놁뒿?덈떎: {path.name}"
        )

    groups = {}
    registered_codes = {}
    current_group = None

    text = path.read_text(encoding="utf-8-sig")

    for line_number, raw_line in enumerate(
        text.splitlines(),
        start=1,
    ):
        line = raw_line.strip()

        if not line or line.startswith("#"):
            continue

        if line.startswith("[") and line.endswith("]"):
            current_group = line[1:-1].strip()

            if not current_group:
                raise ValueError(
                    f"stocks.txt {line_number}?? "
                    "洹몃９紐낆씠 鍮꾩뼱 ?덉뒿?덈떎."
                )

            groups.setdefault(current_group, [])
            continue

        if current_group is None:
            raise ValueError(
                f"stocks.txt {line_number}?? "
                "醫낅ぉ ?꾩뿉 [洹몃９紐???癒쇱? ?묒꽦?섏꽭??"
            )

        fields = [
            value.strip()
            for value in line.split(",")
        ]

        if len(fields) != 2:
            raise ValueError(
                f"stocks.txt {line_number}?? "
                "'醫낅ぉ紐?醫낅ぉ肄붾뱶' ?뺤떇?댁뼱???⑸땲??"
            )

        stock_name, ticker = fields
        invalid_chars = '<>:"/\\|?*'

        if (
            not stock_name
            or stock_name in {".", ".."}
            or any(
                char in stock_name
                for char in invalid_chars
            )
            or any(
                ord(char) < 32
                for char in stock_name
            )
            or stock_name.endswith((".", " "))
        ):
            raise ValueError(
                f"stocks.txt {line_number}?? "
                "?뚯씪紐낆쑝濡??ъ슜?????녿뒗 醫낅ぉ紐낆엯?덈떎."
            )

        if not (
            ticker.isascii()
            and ticker.isdigit()
            and len(ticker) == 6
        ):
            raise ValueError(
                f"stocks.txt {line_number}?? "
                "醫낅ぉ肄붾뱶???レ옄 6?먮━?ъ빞 ?⑸땲??"
            )

        previous_code = registered_codes.get(stock_name)

        if (
            previous_code is not None
            and previous_code != ticker
        ):
            raise ValueError(
                f"stocks.txt {line_number}?? "
                f"'{stock_name}'???쒕줈 ?ㅻⅨ "
                "醫낅ぉ肄붾뱶媛 ?깅줉?섏뿀?듬땲??"
            )

        registered_codes[stock_name] = ticker
        stock_item = (stock_name, ticker)

        if stock_item not in groups[current_group]:
            groups[current_group].append(stock_item)

    groups = {
        group_name: stocks
        for group_name, stocks in groups.items()
        if stocks
    }

    if not groups:
        raise ValueError(
            "stocks.txt???깅줉??醫낅ぉ???놁뒿?덈떎."
        )

    return groups


def save_group_section(path, group_name, items):
    """
    stocks.txt??[洹몃９紐? ?뱀뀡留?援먯껜?섍퀬
    ?섎㉧吏 洹몃９怨?二쇱꽍? 洹몃?濡??좎??⑸땲??

    ??ぉ ?뺤떇: (醫낅ぉ紐? 醫낅ぉ肄붾뱶) ?쒗뵆 紐⑸줉
    """
    lines = path.read_text(
        encoding="utf-8-sig"
    ).splitlines()

    section_header = f"[{group_name}]"

    new_lines = []
    in_section = False
    section_written = False

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            if in_section and not section_written:
                for name, ticker in items:
                    new_lines.append(f"{name},{ticker}")
                section_written = True

            in_section = stripped == section_header
            new_lines.append(line)
            continue

        if in_section:
            continue

        new_lines.append(line)

    if in_section and not section_written:
        for name, ticker in items:
            new_lines.append(f"{name},{ticker}")
        section_written = True

    if not section_written:
        new_lines.extend(
            ["", section_header]
            + [f"{name},{ticker}" for name, ticker in items]
        )

    path.write_text(
        "\n".join(new_lines) + "\n",
        encoding="utf-8",
    )


def save_watch_group(path, watch_stocks):
    """[愿?? ?뱀뀡 援먯껜 ??save_group_section???섑띁?낅땲??"""
    save_group_section(
        path,
        "愿??,
        watch_stocks,
    )


def render_group_reorder(group_name, items, key_prefix="", stocks_file=None):
    """
    洹몃９ 醫낅ぉ???쒖꽌瑜???/ ??踰꾪듉?쇰줈 諛붽씀怨?
    利됱떆 stocks.txt????ν빀?덈떎.

    key_prefix: 媛숈? 洹몃９???붾㈃???щ윭 踰?洹몃┫ ??
    ?꾩젽 ?ㅺ? 寃뱀튂吏 ?딅룄濡??몄텧 ?꾩튂蹂꾨줈 ?ㅻⅤ寃?吏?뺥빀?덈떎.
    """
    if not items:
        st.info(f"[{group_name}] 洹몃９??鍮꾩뼱 ?덉뒿?덈떎.")
        return

    path = Path(stocks_file) if stocks_file else DEFAULT_STOCKS_FILE

    safe_group = re.sub(
        r"\W+",
        "_",
        group_name,
    )

    key_prefix = f"{key_prefix}_" if key_prefix else ""

    for order_index, item in enumerate(items):
        name, ticker = item

        left, middle, right = st.columns([5, 1, 1])

        with left:
            st.markdown(
                f'<div style="padding:6px 0;'
                'font-weight:600;">'
                f'{escape(str(order_index + 1))}. '
                f'{escape(name)} '
                '<span style="color:#808080;'
                'font-size:13px;font-weight:400;">'
                f'({escape(ticker)})'
                '</span></div>',
                unsafe_allow_html=True,
            )

        with middle:
            if st.button(
                "??,
                key=f"{key_prefix}reorder_{safe_group}_up_{order_index}",
                disabled=(order_index == 0),
                use_container_width=True,
            ):
                reordered = list(items)
                reordered[order_index - 1], reordered[order_index] = (
                    reordered[order_index],
                    reordered[order_index - 1],
                )

                save_group_section(
                    path,
                    group_name,
                    reordered,
                )

                st.rerun()

        with right:
            if st.button(
                "?꾨옒",
                key=f"{key_prefix}reorder_{safe_group}_down_{order_index}",
                disabled=(order_index == len(items) - 1),
                use_container_width=True,
            ):
                reordered = list(items)
                reordered[order_index + 1], reordered[order_index] = (
                    reordered[order_index],
                    reordered[order_index + 1],
                )

                save_group_section(
                    path,
                    group_name,
                    reordered,
                )

                st.rerun()

# =========================================================
# 洹몃９ 釉붾줉 ?쒖꽌 蹂寃?
# =========================================================

def split_blocks(path):
    """stocks.txt瑜?(癒몃━留? 洹몃９ 釉붾줉 紐⑸줉)?쇰줈 ?섎닏?덈떎."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()

    preamble, blocks, current = [], [], None

    for line in lines:
        stripped = line.strip()

        if stripped.startswith("[") and stripped.endswith("]"):
            current = {"name": stripped[1:-1].strip(), "lines": [line]}
            blocks.append(current)
            continue

        if current is None:
            preamble.append(line)
        else:
            current["lines"].append(line)

    return preamble, blocks


def save_group_order(path, ordered_names):
    """洹몃９ 釉붾줉???쒖꽌留?諛붽퓠?덈떎(吏묓빀??媛숈쓣 ?뚮쭔)."""
    path = Path(path)
    preamble, blocks = split_blocks(path)

    current = [block["name"] for block in blocks]
    wanted = list(ordered_names)

    if sorted(current) != sorted(wanted):
        raise ValueError(
            "洹몃９ 紐⑸줉???뚯씪怨??ㅻ쫭?덈떎. ?덈줈怨좎묠 ???ㅼ떆 ?쒕룄?섏꽭??"
        )

    by_name = {block["name"]: block for block in blocks}
    new_lines = list(preamble)

    for name in wanted:
        new_lines.extend(by_name[name]["lines"])

    text = "\n".join(line.rstrip() for line in new_lines).rstrip() + "\n"
    temporary = path.parent / f".{path.name}.{uuid.uuid4().hex}.tmp"

    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)

    return wanted


def render_group_order(path, key_prefix="group_order"):
    """洹몃９ 釉붾줉 ?먯껜???쒖꽌瑜?????濡?諛붽퓠?덈떎."""
    try:
        _, blocks = split_blocks(path)

    except OSError as error:
        st.error(f"stocks.txt瑜??쎌? 紐삵뻽?듬땲?? {error}")
        return

    names = [block["name"] for block in blocks]

    if len(names) < 2:
        st.info("?쒖꽌瑜?諛붽? 洹몃９??2媛??댁긽 ?꾩슂?⑸땲??")
        return

    st.caption("  ?? ".join(names))

    for index, name in enumerate(names):
        row = st.columns([5, 1, 1])
        count = sum(
            1 for line in blocks[index]["lines"][1:]
            if line.strip() and not line.strip().startswith("#")
        )
        row[0].markdown(f"**{name}** 쨌 {count}醫낅ぉ")

        if index > 0 and row[1].button(
            "??, key=f"{key_prefix}_up_{index}", help="?꾨줈"
        ):
            order = names[:]
            order[index - 1], order[index] = order[index], order[index - 1]
            save_group_order(path, order)
            st.rerun()

        if index < len(names) - 1 and row[2].button(
            "??, key=f"{key_prefix}_down_{index}", help="?꾨옒濡?
        ):
            order = names[:]
            order[index + 1], order[index] = order[index], order[index + 1]
            save_group_order(path, order)
            st.rerun()
