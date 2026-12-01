# result_store.py
"""
留덉?留?遺꾩꽍 寃곌낵 ?ㅻ깄?룹쓽 ??Β룸났?먯쓣 ?대떦?⑸땲??

Streamlit Cloud?먯꽌 '?ъ젒?랁빐??寃곌낵媛 蹂댁씠寃? ?섎젮硫???媛吏瑜?遺꾨━?댁꽌 遊먯빞 ?⑸땲??

1) ?몄뀡(session_state)? 釉뚮씪?곗? ??씠 ?ロ엳嫄곕굹 ?깆씠 ?좊뱾硫??щ씪吏묐땲??
   -> ?깆씠 ?쒖옉??????μ냼?먯꽌 ?쎌뼱? 蹂듭썝?댁빞 ?⑸땲??

2) 而⑦뀒?대꼫 ?뚯씪?쒖뒪?쒖? ?щ같??deploy)? ?ъ떆????珥덇린?붾맗?덈떎.
   -> 濡쒖뺄 ?뚯씪留뚯쑝濡쒕뒗 '?곴뎄 蹂닿?'??蹂댁옣?섏? ?딆뒿?덈떎.
      洹몃옒??媛숈? ?ㅻ깄?룹쓣 ??濡쒖뺄(gzip), ???몃? HTTP ??μ냼,
         ???ъ슜?먭? 吏곸젒 ?대젮諛쏄린/?щ━湲?濡?紐⑤몢 ?ㅻ０ ???덇쾶 ?⑸땲??

?ㅻ깄???뺤떇(踰꾩쟾 9)
    {
      "version": 9,
      "saved_at": "2026-11-19T16:40:00+09:00",
      "complete": true | false,          # ?ㅽ뻾???앷퉴吏 媛붾뒗吏
      "period": ["2023-11-19", "2026-11-19"],
      "meta": {"recent_signal_days": 7, "recent_signal_limit": 3},
      "records": [...],
      "results": [
         {
           "stock_name", "ticker", "latest", "messages",
           "image_filename",              # img/ ?대뜑???먮낯 PNG ?대쫫
           "preview": {mime,width,height,bytes,data(b64)},  # ??⑸웾 JPEG
           "weekly_signals", "combined_signals", "metrics", "trades"
         }
      ]
    }

李⑦듃瑜??먮낯 PNG濡??듭㎏濡??ｌ? ?딅뒗 ?댁쑀:
    300dpi 5?⑤꼸 PNG???λ떦 1~3MB?닿퀬 base64濡?33% ??而ㅼ쭛?덈떎.
    20醫낅ぉ?대㈃ ?섏떗 MB -> Streamlit Cloud(1GB)?먯꽌 ??Β룸났?먯씠
    ?먮젮吏嫄곕굹 ?ㅽ뙣?⑸땲?? 洹몃옒???ㅻ깄?룹뿉????1200px JPEG
    誘몃━蹂닿린留??닿퀬, ?먮낯? img/ ?대뜑 ?뚯씪??洹몃?濡?李몄“?⑸땲??
"""

from __future__ import annotations

import base64
import gzip
import io
import json
import math
import os
import uuid
from datetime import date, datetime
from numbers import Integral, Real
from pathlib import Path

import pandas as pd
from PIL import Image

# ???ㅻ깄?????대쫫 蹂寃??????쎌쓣 ?????ㅻ줈 ??꺼 以띾땲??
LEGACY_LATEST_KEYS = {
    "?좊ぉ誘??좏샇": "?좊ぉ誘?,
    "?좊ぉ誘??좏샇??: "?좊ぉ誘쇱씪",
    "?좊ぉ誘??좏샇 寃쎄낵??: "?좊ぉ誘?寃쎄낵??,
    "?좊ぉ誘??좏샇 ?뚮큺?쇱닔": "?좊ぉ誘??뚮큺?쇱닔",
    "?좊ぉ誘?留ㅻ룄 ?좏샇": "?좊ぉ誘?留ㅻ룄",
    "?좊ぉ誘?留ㅻ룄 ?좏샇??: "?좊ぉ誘?留ㅻ룄??,
    "?좊ぉ誘?留ㅻ룄 ?좏샇 寃쎄낵??: "?좊ぉ誘?留ㅻ룄 寃쎄낵??,
    "?붾툝 ?좏샇": "?붾툝?⑦꽩",
    "?붾툝 ?좏샇??: "?붾툝?⑦꽩??,
    "Weekly ?좏샇": "二퍶O",
    "Weekly ?좏샇??: "二퍶O??,
    "Weekly+Monthly ?좏샇": "?봎O",
    "Weekly+Monthly ?좏샇??: "?봎O??,
    "Weekly+MA5 ?좏샇": "二퍶O(+MA5)",
    "Weekly+MA5 ?좏샇??: "二퍶O(+MA5)??,
    "?뱀씪 Weekly ?좏샇": "?뱀씪 二퍶O",
    "?뱀씪 Weekly+Monthly ?좏샇": "?뱀씪 ?봎O",
    "?뱀씪 Weekly+MA5 ?좏샇": "?뱀씪 二퍶O(+MA5)",
}


def migrate_keys(value):
    """dict ?덉쓽 ???ㅻ? ???ㅻ줈 諛붽퓠?덈떎(以묒꺽 援ъ“ ?꾩껜)."""
    if isinstance(value, dict):
        return {
            LEGACY_LATEST_KEYS.get(key, key): migrate_keys(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [migrate_keys(item) for item in value]

    return value


SNAPSHOT_VERSION = 16

# 誘몃━蹂닿린 ?ㅼ젙 (?ㅻ깄??1嫄댁씠 ??MB瑜??섏? ?딅룄濡?
PREVIEW_MAX_WIDTH = 1200
PREVIEW_QUALITIES = (82, 75, 68, 60, 52, 44)
PREVIEW_TARGET_BYTES = 320_000

REQUIRED_LATEST_KEYS = {
    "二퍶O",
    "?봎O",
    "二퍶O??,
    "?봎O??,
    "?좏샇 議고쉶 ?쇱닔",
    "PER",
    "PER 遺꾧린",
}


class SnapshotError(ValueError):
    """???寃곌낵瑜?蹂듭썝?????놁쓣 ??諛쒖깮?⑸땲???ъ슜?먯뿉寃?蹂댁뿬以?硫붿떆吏)."""


# =========================================================
# JSON 蹂??# =========================================================

def json_safe(value):
    """pandas/numpy 媛믨낵 寃곗륫媛믪쓣 ?꾧꺽??JSON 媛믪쑝濡?諛붽퓠?덈떎."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None

    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}

    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]

    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()

    if isinstance(value, bool):
        return value

    if isinstance(value, Integral):
        return int(value)

    if isinstance(value, Real):
        number = float(value)
        return number if math.isfinite(number) else None

    if isinstance(value, str):
        return value

    if hasattr(value, "item"):  # numpy scalar
        return json_safe(value.item())

    raise TypeError(
        "JSON?쇰줈 ??ν븷 ???녿뒗 ?먮즺?뺤엯?덈떎: "
        f"{type(value).__name__}"
    )


def frame_to_json(frame):
    """
    DataFrame???몃뜳?ㅒ톎type源뚯? 蹂댁〈?섎뒗 JSON(dict)?쇰줈 諛붽퓠?덈떎.

    dtype???④퍡 ??ν븯???댁쑀:
        to_json/read_json ?뺣났?먯꽌 60.0 -> 60(int)泥섎읆
        ?쒖떆 ?뺤떇??諛붾뚯뼱 ?밸쪧 '60.0%'媛 '60%'濡?蹂댁씠??臾몄젣瑜?留됱뒿?덈떎.
    """
    if frame is None or not isinstance(frame, pd.DataFrame):
        return None

    return {
        "data": json.loads(
            frame.to_json(
                orient="split",
                date_format="iso",
                force_ascii=False,
            )
        ),
        "dtypes": {
            str(column): str(dtype)
            for column, dtype in frame.dtypes.items()
        },
    }


def json_to_frame(data):
    """frame_to_json??寃곌낵瑜?DataFrame?쇰줈 ?섎룎由쎈땲??援ы삎?앸룄 ?덉슜)."""
    if not data:
        return pd.DataFrame()

    # ?좏삎??{"data": {split}, "dtypes": {...}}
    # 援ы삎??{columns, index, data(list)} ??'data' ?ㅺ? 由ъ뒪?몄씠誘濡?援щ텇 ?꾩슂
    if isinstance(data, dict) and isinstance(data.get("data"), dict):
        split = data["data"]
        dtypes = data.get("dtypes") or {}
    else:  # ?댁쟾 ?뺤떇(plain split)
        split = data
        dtypes = {}

    if not split:
        return pd.DataFrame()

    frame = pd.read_json(
        io.StringIO(json.dumps(split, ensure_ascii=False)),
        orient="split",
    )

    for column, dtype in dtypes.items():
        if column not in frame.columns:
            continue

        try:
            frame[column] = frame[column].astype(dtype)
        except (TypeError, ValueError):
            pass  # 罹먯뒪??遺덇??섎㈃ pandas 異붾줎媛믪쓣 洹몃?濡??곷땲??

    return frame


# =========================================================
# 李⑦듃 誘몃━蹂닿린
# =========================================================

def make_preview(png_bytes, max_width=PREVIEW_MAX_WIDTH):
    """PNG瑜??ㅻ깄?룹슜 JPEG 誘몃━蹂닿린濡?以꾩엯?덈떎."""
    if not png_bytes:
        return None

    with Image.open(io.BytesIO(png_bytes)) as image:
        image.load()

        if image.mode != "RGB":
            image = image.convert("RGB")

        if image.width > max_width:
            ratio = max_width / float(image.width)
            height = max(1, int(round(image.height * ratio)))
            image = image.resize((max_width, height), Image.LANCZOS)

        chosen = b""

        for quality in PREVIEW_QUALITIES:
            buffer = io.BytesIO()
            image.save(
                buffer,
                format="JPEG",
                quality=quality,
                optimize=True,
            )
            chosen = buffer.getvalue()

            if len(chosen) <= PREVIEW_TARGET_BYTES:
                break

        width, height = image.size

    return {
        "mime": "image/jpeg",
        "width": width,
        "height": height,
        "bytes": len(chosen),
        "data": base64.b64encode(chosen).decode("ascii"),
    }


# =========================================================
# ?ㅻ깄???앹꽦 / 蹂듭썝
# =========================================================

def build_snapshot(
    results,
    records,
    period,
    saved_at=None,
    complete=False,
    meta=None,
    source="app",
):
    """遺꾩꽍 寃곌낵 紐⑸줉?????媛?ν븳 ?ㅻ깄??dict)?쇰줈 留뚮벊?덈떎."""
    if not results:
        raise SnapshotError("??ν븷 遺꾩꽍 寃곌낵媛 ?놁뒿?덈떎.")

    saved_at = saved_at or datetime.now().astimezone().isoformat(
        timespec="seconds"
    )

    items = []

    for result in results:
        items.append({
            "stock_name": result["stock_name"],
            "ticker": result["ticker"],
            "latest": json_safe(result.get("latest") or {}),
            "nomad_stats": json_safe(result.get("nomad_stats") or {}),
            "nomad_sell_stats": json_safe(result.get("nomad_sell_stats") or {}),
            "double_stats": json_safe(result.get("double_stats") or {}),
            "ma_stats": json_safe(result.get("ma_stats") or {}),
            "messages": json_safe(result.get("messages") or []),
            "image_filename": result.get("image_filename"),
            "preview": make_preview(result.get("png_bytes")),
            "weekly_signals": frame_to_json(result.get("weekly_signals")),
            "combined_signals": frame_to_json(result.get("combined_signals")),
            "metrics": frame_to_json(result.get("metrics")),
            "trades": {
                strategy: frame_to_json(frame)
                for strategy, frame in (result.get("trades") or {}).items()
            },
        })

    return {
        "version": SNAPSHOT_VERSION,
        "saved_at": saved_at,
        "source": str(source),          # "app" | "batch"
        "complete": bool(complete),
        "period": list(period) if period else None,
        "meta": dict(meta or {}),
        "records": json_safe(list(records or [])),
        "results": items,
    }


def restore_snapshot(payload, image_dir=None):
    """
    ?ㅻ깄?룹쓣 ?몄뀡?먯꽌 ?곕뒗 寃곌낵 紐⑸줉?쇰줈 ?섎룎由쎈땲??

    李⑦듃????img/ ?대뜑???먮낯 PNG瑜?癒쇱? 李얘퀬,
             ???놁쑝硫??ㅻ깄?룹뿉 ??JPEG 誘몃━蹂닿린瑜??ъ슜?⑸땲??
    """
    if not isinstance(payload, dict):
        raise SnapshotError("???寃곌낵媛 鍮꾩뼱 ?덉뒿?덈떎.")

    version = payload.get("version")

    if version != SNAPSHOT_VERSION:
        raise SnapshotError(
            f"???寃곌낵 ?뺤떇???ㅻ쫭?덈떎(???踰꾩쟾 {version}, "
            f"?꾩옱 {SNAPSHOT_VERSION})."
        )

    items = payload.get("results") or []

    if not items:
        raise SnapshotError("???寃곌낵??醫낅ぉ ?곗씠?곌? ?놁뒿?덈떎.")

    meta = payload.get("meta") or {}
    expected_days = meta.get("recent_signal_days")
    expected_limit = meta.get("recent_signal_limit")

    results = []
    notes = []

    preview_count = 0

    for item in items:
        latest = item.get("latest") or {}
        missing = REQUIRED_LATEST_KEYS - set(latest)

        if missing:
            raise SnapshotError(
                "???寃곌낵??理쒖떊 ?좏샇쨌PER ?뺣낫媛 ?놁뒿?덈떎"
                f"(?꾨씫: {', '.join(sorted(missing))})."
            )

        if expected_days and latest.get("?좏샇 議고쉶 ?쇱닔") != expected_days:
            raise SnapshotError(
                "???寃곌낵???좏샇 議고쉶 湲곌컙???꾩옱 ?ㅼ젙怨??ㅻ쫭?덈떎."
            )

        if (
            expected_limit
            and latest.get("?좏샇 媛쒖닔 ?쒗븳") is not None
            and latest.get("?좏샇 媛쒖닔 ?쒗븳") != expected_limit
        ):
            raise SnapshotError(
                "???寃곌낵???좏샇 媛쒖닔 ?ㅼ젙???꾩옱? ?ㅻ쫭?덈떎."
            )

        image_bytes = None
        image_mime = "image/png"
        image_name = item.get("image_filename")
        image_note = None
        is_preview = False

        if image_dir is not None and image_name:
            candidate = Path(image_dir) / str(image_name)

            if candidate.is_file():
                image_bytes = candidate.read_bytes()

        if image_bytes is None:
            preview = item.get("preview")

            if preview and preview.get("data"):
                image_bytes = base64.b64decode(preview["data"])
                image_mime = preview.get("mime") or "image/jpeg"
                is_preview = True
                preview_count += 1
                image_note = (
                    "?먮낯 李⑦듃 ?뚯씪(img/)???놁뼱 ?뺤텞 誘몃━蹂닿린濡??쒖떆?⑸땲?? "
                    "?먮낯???꾩슂?섎㈃ '遺꾩꽍 ?ㅽ뻾'???ㅼ떆 ?뚮윭 二쇱꽭??"
                )

                if image_name:
                    image_name = str(
                        Path(str(image_name)).with_suffix(".jpg")
                    )

        results.append({
            "stock_name": item["stock_name"],
            "ticker": item["ticker"],
            "latest": latest,
            "nomad_stats": item.get("nomad_stats") or {},
            "nomad_sell_stats": item.get("nomad_sell_stats") or {},
            "double_stats": item.get("double_stats") or {},
            "ma_stats": item.get("ma_stats") or {},
            "messages": item.get("messages") or [],
            "image_filename": item.get("image_filename"),
            "image_download_name": image_name,
            "image_mime": image_mime,
            "image_is_preview": is_preview,
            "image_note": image_note,
            "png_bytes": image_bytes,
            "weekly_signals": json_to_frame(item.get("weekly_signals")),
            "combined_signals": json_to_frame(item.get("combined_signals")),
            "metrics": json_to_frame(item.get("metrics")),
            "trades": {
                strategy: json_to_frame(frame_data)
                for strategy, frame_data in (item.get("trades") or {}).items()
            },
        })

    if not results:
        raise SnapshotError("蹂듭썝?????덈뒗 醫낅ぉ 寃곌낵媛 ?놁뒿?덈떎.")

    if not payload.get("complete", True):
        notes.append(
            f"留덉?留??ㅽ뻾???앸굹湲??꾩뿉 ??λ맂 遺遺?寃곌낵?낅땲??
            f"(醫낅ぉ {len(results)}媛?."
        )

    if preview_count:
        notes.append(
            f"{preview_count}媛?醫낅ぉ??李⑦듃???먮낯 PNG媛 ?놁뼱 "
            "誘몃━蹂닿린濡??쒖떆?⑸땲??"
        )

    return {
        "results": results,
        "records": payload.get("records") or [],
        "period": payload.get("period"),
        "saved_at": payload.get("saved_at"),
        "source": payload.get("source") or "app",
        "complete": bool(payload.get("complete", True)),
        "notes": notes,
    }


# =========================================================
# 吏곷젹??# =========================================================

def dumps(payload):
    """?ㅻ깄?룹쓣 gzip ?뺤텞 JSON 諛붿씠?몃줈 留뚮벊?덈떎."""
    text = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    return gzip.compress(text.encode("utf-8"), compresslevel=6)


def loads(blob):
    """gzip ?먮뒗 ?쇰컲 JSON 諛붿씠?몃? ?ㅻ깄??dict)?쇰줈 ?쎌뒿?덈떎."""
    if isinstance(blob, str):
        blob = blob.encode("utf-8")

    if not isinstance(blob, (bytes, bytearray)):
        raise SnapshotError("????뚯씪 ?뺤떇???쎌쓣 ???놁뒿?덈떎.")

    if bytes(blob[:2]) == b"\x1f\x8b":
        blob = gzip.decompress(blob)

    return json.loads(bytes(blob).decode("utf-8"))


# =========================================================
# ??μ냼 援ы쁽
# =========================================================

class LocalStore:
    """而⑦뀒?대꼫 ?뚯씪?쒖뒪?쒖뿉 gzip ?ㅻ깄?룹쓣 ?먯옄?곸쑝濡?湲곕줉?⑸땲??

    二쇱쓽: Streamlit Cloud???щ같??룹옱?쒖옉 ?????뚯씪???щ씪吏묐땲??
    媛숈? 而⑦뀒?대꼫媛 ?댁븘 ?덈뒗 ?숈븞??'?ъ젒??蹂듭썝'? ????μ냼濡?異⑸텇?⑸땲??
    """

    backend = "local"

    def __init__(self, path):
        self.path = Path(path)
        self.last_size = 0

    def save(self, payload):
        data = dumps(payload)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.parent / f".{self.path.name}.{uuid.uuid4().hex}.tmp"

        try:
            temporary.write_bytes(data)
            os.replace(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

        self.last_size = len(data)
        return len(data)

    def load(self):
        if not self.path.is_file():
            return None

        self.last_size = self.path.stat().st_size
        return loads(self.path.read_bytes())

    def download_bytes(self):
        if not self.path.is_file():
            return None

        return self.path.read_bytes()

    def describe(self):
        return f"濡쒖뺄 ?뚯씪 쨌 output/{self.path.name}"


class HttpStore:
    """?몃? HTTP ??μ냼(S3 presigned URL, Supabase Storage ????蹂닿??⑸땲??

    st.secrets ?덉떆:
        [result_store]
        backend = "http"
        url = "https://.../last_analysis.json.gz"
        token = "..."      # Authorization: Bearer (?좏깮)
    """

    backend = "http"

    def __init__(self, url, token=None, timeout=20):
        self.url = str(url)
        self.token = token
        self.timeout = timeout
        self.last_size = 0

    def _headers(self):
        headers = {"Content-Type": "application/gzip"}

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        return headers

    def _requests(self):
        import requests  # 吏??import: 濡쒖뺄 紐⑤뱶?먯꽌???꾩슂 ?놁뒿?덈떎.

        return requests

    def save(self, payload):
        requests = self._requests()
        data = dumps(payload)

        response = requests.put(
            self.url,
            data=data,
            headers=self._headers(),
            timeout=self.timeout,
        )
        response.raise_for_status()

        self.last_size = len(data)
        return len(data)

    def load(self):
        requests = self._requests()

        response = requests.get(
            self.url,
            headers=self._headers(),
            timeout=self.timeout,
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()

        self.last_size = len(response.content)
        return loads(response.content)

    def download_bytes(self):
        requests = self._requests()

        response = requests.get(
            self.url,
            headers=self._headers(),
            timeout=self.timeout,
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()
        return response.content

    def describe(self):
        return "?몃? HTTP ??μ냼"


class GitHubStore:
    """
    GitHub ??μ냼??而ㅻ컠???ㅻ깄?룹쓣 ?쎌뒿?덈떎(?쎄린 ?꾩슜).

    ???꾩슂?쒓?
        Actions媛 寃곌낵瑜???μ냼??而ㅻ컠?대룄 Streamlit Cloud媛
        ??긽 利됱떆 ?щ같?щ릺??寃껋? ?꾨떃?덈떎(?섎룞 ?ъ떆?뫢룸툕?쒖튂 遺덉씪移???.
        洹몃윭硫??깆? ???뚯씪??怨꾩냽 蹂댁뿬 以띾땲??
        ????μ냼瑜??곕㈃ ?깆씠 源⑥뼱???뚮쭏????μ냼??理쒖떊 ?ㅻ깄?룹쓣
        吏곸젒 媛?몄삤誘濡? ?щ같?щ? 湲곕떎由ъ? ?딄퀬 寃곌낵瑜?蹂????덉뒿?덈떎.

    ?ㅼ젙 ?덉떆 (.streamlit/secrets.toml)
        [result_store]
        backend = "github"
        repo    = "owner/repo"
        path    = "output/last_analysis.json.gz"
        branch  = "main"
        token   = "ghp_..."     # private ??μ냼硫??꾩슂
    """

    backend = "github"

    def __init__(
        self,
        repo,
        path="output/last_analysis.json.gz",
        branch="main",
        token=None,
        api_base="https://api.github.com",
        timeout=20,
    ):
        self.repo = str(repo).strip().strip("/")
        self.path = str(path).lstrip("/")
        self.branch = str(branch or "main")
        self.token = token
        self.api_base = api_base.rstrip("/")
        self.timeout = timeout
        self.last_size = 0

    @property
    def raw_url(self):
        return f"{self.api_base}/repos/{self.repo}/contents/{self.path}"

    def _session(self):
        import requests  # 吏??import

        session = requests.Session()
        headers = {
            "Accept": "application/vnd.github.raw",
            "X-GitHub-Api-Version": "2022-11-28",
        }

        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        session.headers.update(headers)
        return session

    def fetch_bytes(self):
        """?ㅻ깄???먮낯 諛붿씠?몃? 媛?몄샃?덈떎(?놁쑝硫?None)."""
        session = self._session()

        response = session.get(
            self.raw_url,
            params={"ref": self.branch},
            timeout=self.timeout,
        )

        if response.status_code == 404:
            return None

        response.raise_for_status()

        content = response.content
        self.last_size = len(content)
        return content

    def load(self):
        content = self.fetch_bytes()
        return loads(content) if content else None

    def download_bytes(self):
        return self.fetch_bytes()

    def save(self, payload):
        # 諛곗튂??git commit?쇰줈 ?щ┰?덈떎. ?깆뿉?쒕뒗 濡쒖뺄????ν빀?덈떎.
        raise SnapshotError(
            "GitHub ??μ냼???쎄린 ?꾩슜?낅땲??寃곌낵??諛곗튂媛 而ㅻ컠?⑸땲??."
        )

    def describe(self):
        return f"GitHub {self.repo} 쨌 {self.branch}:{self.path}"


class FallbackStore:
    """
    ?щ윭 ??μ냼瑜??④퍡 ?ъ슜?⑸땲??

    - ?쎄린: ?????쎌뼱 '??理쒖떊(saved_at)' ?ㅻ깄?룹쓣 ?곷땲??
    - ?곌린: 濡쒖뺄????ν빀?덈떎(?먭꺽? ?쎄린 ?꾩슜).
    """

    backend = "fallback"

    def __init__(self, stores, writer=None):
        self.stores = [store for store in stores if store is not None]
        self.writer = writer or self.stores[-1]
        self.last_size = 0

    @staticmethod
    def _saved_at(payload):
        return str((payload or {}).get("saved_at") or "")

    def load(self):
        newest = None

        for store in self.stores:
            try:
                payload = store.load()

            except Exception:
                continue  # ????μ냼 ?μ븷媛 蹂듭썝??留됱? ?딄쾶

            if not payload:
                continue

            if newest is None or self._saved_at(payload) > self._saved_at(newest):
                newest = payload

        if newest is not None:
            self.last_size = len(dumps(newest))

        return newest

    def save(self, payload):
        return self.writer.save(payload)

    def download_bytes(self):
        for store in self.stores:
            try:
                data = store.download_bytes()

            except Exception:
                continue

            if data:
                return migrate_keys(data)

        return None

    def describe(self):
        return " 쨌 ".join(store.describe() for store in self.stores)


def make_store(base_dir, secrets=None, filename="last_analysis.json.gz"):
    """
    ?ㅼ젙??留욌뒗 ??μ냼瑜?留뚮벊?덈떎.

    backend = "local"   (湲곕낯) output/ ?꾨옒 ?뚯씪
    backend = "http"    ?몃? HTTP ??μ냼(?쎄린/?곌린)
    backend = "github"  ??μ냼??而ㅻ컠???ㅻ깄???쎄린 + 濡쒖뺄 ?곌린
    """
    config = {}

    try:
        container = (secrets or {}).get("result_store")

        if container:
            config = dict(container)
    except Exception:
        config = {}

    backend = str(config.get("backend", "local")).strip().lower()
    local = LocalStore(Path(base_dir) / "output" / filename)

    if backend in {"github", "repo", "git"} and config.get("repo"):
        remote = GitHubStore(
            repo=config["repo"],
            path=config.get("path") or f"output/{filename}",
            branch=config.get("branch") or "main",
            token=config.get("token"),
        )
        return FallbackStore([remote, local], writer=local)

    if backend in {"http", "https", "s3", "supabase", "webdav"}:
        url = config.get("url")

        if url:
            return HttpStore(url, token=config.get("token"))

    return local
