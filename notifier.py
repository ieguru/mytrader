# notifier.py
"""
諛곗튂 寃곌낵瑜??붾젅洹몃옩?쇰줈 蹂대깄?덈떎.

?ㅺ퀎 ?먯튃
- ?붾젅洹몃옩 ?μ븷媛 諛곗튂瑜??ㅽ뙣?쒗궎吏 ?딆뒿?덈떎(?몄텧遺?먯꽌 ?덉쇅瑜??≪닔).
- 硫붿떆吏??4096???쒗븳???덉뼱 ?먮룞 遺꾪븷?⑸땲??
- HTML parse_mode ?ъ슜: MarkdownV2???댁뒪耳?댄봽 洹쒖튃??源뚮떎濡쒖썙
  醫낅ぉ紐낆뿉 ?뱀닔臾몄옄媛 ?ㅼ뼱?ㅻ㈃ 議곗슜???ㅽ뙣?⑸땲?? HTML?
  &, <, > ??媛吏留?escape?섎㈃ ?⑸땲??
- 429(Too Many Requests)??retry_after留뚰겮 湲곕떎?몃떎媛 ?ъ떆?꾪빀?덈떎.
- ?좏샇媛 ?녿뒗 ?좎뿉???붿빟??蹂대깄?덈떎. '議곗슜????= ?μ븷'瑜?  援щ텇?????녾쾶 ?섍린 ?뚮Ц?낅땲??

?섍꼍蹂??/ secrets
    TELEGRAM_BOT_TOKEN   BotFather媛 以 ?좏겙
    TELEGRAM_CHAT_ID     諛쏆쓣 chat_id (媛쒖씤/洹몃９)
    TELEGRAM_DISABLE=1   ?뚮┝ ?꾧린(?뚯뒪?몄슜)
"""

from __future__ import annotations

import html
import math
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

TELEGRAM_LIMIT = 4096
SAFE_LIMIT = 3800          # 遺꾪븷 ?ъ쑀(?ㅻ뜑/?명꽣 ?먮━)
DEFAULT_API_BASE = "https://api.telegram.org"

BUY_LABEL = "留ㅼ닔"
SELL_LABEL = "留ㅻ룄"


class TelegramError(RuntimeError):
    """?붾젅洹몃옩 API媛 ok=false ?먮뒗 ?덉긽 諛??묐떟??以 寃쎌슦."""


# =========================================================
# ?ㅼ젙
# =========================================================

@dataclass
class TelegramConfig:
    token: str = ""
    chat_id: str = ""
    api_base: str = DEFAULT_API_BASE
    timeout: int = 20
    retries: int = 3
    max_photos: int = 3

    @property
    def configured(self):
        return bool(self.token and self.chat_id)


def config_from_env(environ, api_base=None):
    """?섍꼍蹂?섏뿉???ㅼ젙???쎌뒿?덈떎."""
    return TelegramConfig(
        token=str(environ.get("TELEGRAM_BOT_TOKEN") or "").strip(),
        chat_id=str(environ.get("TELEGRAM_CHAT_ID") or "").strip(),
        api_base=api_base or DEFAULT_API_BASE,
        max_photos=int(environ.get("TELEGRAM_MAX_PHOTOS") or 3),
    )


def notification_disabled(environ):
    value = str(environ.get("TELEGRAM_DISABLE") or "").strip().lower()
    return value in {"1", "true", "yes", "on"}


# =========================================================
# 硫붿떆吏 議곕┰
# =========================================================

def esc(value):
    """HTML parse_mode??escape."""
    return html.escape(str(value), quote=False)


def format_price(value):
    try:
        number = float(value)

        if not math.isfinite(number):  # NaN/Infinity
            return "-"

        return f"{number:,.0f}"
    except (TypeError, ValueError):
        return "-"


def format_per(value):
    try:
        number = float(value)

        if not math.isfinite(number):
            return "-"

        return f"{number:.1f}"
    except (TypeError, ValueError):
        return "-"


def build_summary(records, run_date=None, title="?쇱씪 醫낅ぉ 遺꾩꽍"):
    """
    諛곗튂 ?ㅽ뻾 ?댁뿭(records)?쇰줈 ?붾젅洹몃옩 ?붿빟 HTML??留뚮벊?덈떎.

    records ??ぉ( batch_daily.py媛 留뚮뱶???뺤떇 )
        醫낅ぉ紐? 醫낅ぉ肄붾뱶, ?곹깭(?꾨즺/?ㅽ뙣),
        湲곗??? ?좏샇, ?좏샇?? 醫낃?, PER, 李⑦듃, 寃쎄퀬
    """
    records = list(records or [])
    done = [r for r in records if r.get("?곹깭") == "?꾨즺"]
    failed = [r for r in records if r.get("?곹깭") == "?ㅽ뙣"]

    buys = [r for r in done if r.get("?좏샇") == BUY_LABEL]
    sells = [r for r in done if r.get("?좏샇") == SELL_LABEL]
    quiet = [
        r for r in done
        if r.get("?좏샇") not in (BUY_LABEL, SELL_LABEL)
    ]

    # ?곗씠??湲곗??? 媛??留롮씠 ?깆옣??媛??댁옣?쇱씠硫?吏곸쟾 嫄곕옒??
    basis = ""
    if done:
        counts = {}
        for row in done:
            key = str(row.get("湲곗???) or "")
            counts[key] = counts.get(key, 0) + 1
        basis = max(counts, key=counts.get)

    header = f"?뱤 <b>{esc(title)}</b>"

    if run_date:
        header += f" 쨌 {esc(run_date)}"

    lines = [header]

    if basis:
        lines.append(f"?곗씠??湲곗???<b>{esc(basis)}</b>")

    lines.append(
        f"?꾨즺 <b>{len(done)}</b> / ?ㅽ뙣 <b>{len(failed)}</b>"
        f" / ?꾩껜 <b>{len(records)}</b>"
    )
    lines.append("")

    def signal_block(rows, icon, label):
        if not rows:
            return

        lines.append(f"{icon} <b>{label} {len(rows)}醫낅ぉ</b>")

        for row in rows:
            name = esc(row.get("醫낅ぉ紐?, "?"))
            price = format_price(row.get("醫낃?"))
            per = format_per(row.get("PER"))
            day = str(row.get("?좏샇??) or "")
            tail = f" 쨌 PER {per}" if per != "-" else ""
            when = f" ({esc(day)})" if day else ""
            lines.append(
                f"??<b>{name}</b> ??{price}??tail}{when}"
            )

        lines.append("")

    signal_block(buys, "?윟", "留ㅼ닔 ?좏샇")
    signal_block(sells, "?뵶", "留ㅻ룄 ?좏샇")

    if not buys and not sells:
        lines.append("???ㅻ뒛 ??留ㅻℓ ?좏샇???놁뒿?덈떎.")
        lines.append("")

    if quiet:
        lines.append(f"???좏샇 ?놁쓬 {len(quiet)}醫낅ぉ")

    # PER 怨꾩궛 媛??醫낅ぉ ???щТ ?묒? ?좊Т ?뚯븙??
    per_ready = sum(
        1 for row in done
        if format_per(row.get("PER")) != "-"
    )
    lines.append(
        f"?뱞 PER ?곗텧 {per_ready}/{len(done)}醫낅ぉ"
        " (?묒? ?녿뒗 醫낅ぉ? 紐⑺몴媛쨌PER ?쒖쇅)"
    )

    warned = [r for r in done if str(r.get("寃쎄퀬") or "").strip()]
    if warned:
        lines.append(f"?좑툘 寃쎄퀬 {len(warned)}醫낅ぉ")

    if failed:
        lines.append("")
        lines.append(f"??<b>?ㅽ뙣 {len(failed)}醫낅ぉ</b>")

        for row in failed[:5]:
            reason = str(row.get("寃쎄퀬") or "")[:120]
            lines.append(
                f"??{esc(row.get('醫낅ぉ紐?, '?'))}: {esc(reason)}"
            )

        if len(failed) > 5:
            lines.append(f"????{len(failed) - 5}醫낅ぉ")

    return "\n".join(lines)


def split_message(text, limit=SAFE_LIMIT):
    """4096???쒗븳??留욎떠 以??⑥쐞濡??섎닏?덈떎."""
    if len(text) <= limit:
        return [text]

    chunks = []
    current = ""

    for line in text.split("\n"):
        # ??以꾩씠 limit蹂대떎 湲몃㈃ 媛뺤젣濡??먮쫭?덈떎.
        while len(line) > limit:
            if current:
                chunks.append(current)
                current = ""

            chunks.append(line[:limit])
            line = line[limit:]

        candidate = f"{current}\n{line}" if current else line

        if len(candidate) > limit:
            chunks.append(current)
            current = line
        else:
            current = candidate

    if current:
        chunks.append(current)

    total = len(chunks)

    return [
        f"{chunk}\n\n<i>({index}/{total})</i>"
        for index, chunk in enumerate(chunks, start=1)
    ]


# =========================================================
# ?꾩넚
# =========================================================

@dataclass
class TelegramNotifier:
    config: TelegramConfig
    session: object = None            # requests.Session 二쇱엯(?뚯뒪?몄슜)
    sleep: object = field(default=time.sleep)
    sent: list = field(default_factory=list)

    def __post_init__(self):
        if self.session is None:
            import requests

            self.session = requests.Session()

    def _url(self, method):
        return f"{self.config.api_base}/bot{self.config.token}/{method}"

    def _handle(self, response):
        try:
            payload = response.json()
        except ValueError:
            raise TelegramError(
                f"?묐떟???댁꽍?????놁뒿?덈떎(HTTP {response.status_code})"
            ) from None

        if payload.get("ok"):
            return payload.get("result")

        description = payload.get("description", "?????녿뒗 ?ㅻ쪟")
        error_code = payload.get("error_code", response.status_code)
        raise TelegramError(f"{error_code}: {description}")

    def _request(self, method, json_body=None, files=None, data=None):
        """429/5xx???ъ떆?꾪븯怨? 4xx??利됱떆 ?ㅽ뙣?⑸땲??"""
        last_error = None

        for attempt in range(1, self.config.retries + 1):
            try:
                response = self.session.post(
                    self._url(method),
                    json=json_body,
                    files=files,
                    data=data,
                    timeout=self.config.timeout,
                )
            except Exception as error:      # ?ㅽ듃?뚰겕 ?ㅻ쪟
                last_error = TelegramError(
                    f"?ㅽ듃?뚰겕 ?ㅻ쪟: {type(error).__name__}"
                )

                if attempt < self.config.retries:
                    self.sleep(2 * attempt)

                continue

            if response.status_code == 429:
                retry_after = 3

                try:
                    retry_after = int(
                        response.json()
                        .get("parameters", {})
                        .get("retry_after", 3)
                    )
                except (ValueError, TypeError):
                    pass

                last_error = TelegramError("429: ?붿껌???덈Т 留롮뒿?덈떎")

                if attempt < self.config.retries:
                    logger.warning(
                        "?붾젅洹몃옩 429 ??%s珥????ъ떆??, retry_after
                    )
                    self.sleep(retry_after)

                continue

            if response.status_code >= 500:
                last_error = TelegramError(
                    f"{response.status_code}: ?쒕쾭 ?ㅻ쪟"
                )

                if attempt < self.config.retries:
                    self.sleep(2 * attempt)

                continue

            return self._handle(response)

        raise last_error or TelegramError("?꾩넚???ㅽ뙣?덉뒿?덈떎")

    # -----------------------------------------------------
    # 怨듦컻 API
    # -----------------------------------------------------

    def find_chat_ids(self):
        """理쒓렐 硫붿떆吏?먯꽌 chat_id ?꾨낫瑜?李얠뒿?덈떎(?ㅼ젙 ?꾩슦誘?."""
        updates = self._request("getUpdates", json_body={"limit": 20})

        found = []

        for update in updates or []:
            message = (
                update.get("message")
                or update.get("channel_post")
                or update.get("edited_message")
                or {}
            )
            chat = message.get("chat") or {}
            chat_id = chat.get("id")

            if chat_id is None:
                continue

            label = (
                chat.get("title")
                or chat.get("username")
                or chat.get("first_name")
                or ""
            )
            item = (str(chat_id), str(label))

            if item not in found:
                found.append(item)

        return found

    def send_message(self, text):
        """HTML 硫붿떆吏瑜?(?꾩슂?섎㈃ ?щ윭 媛쒕줈) 蹂대깄?덈떎."""
        if not self.config.configured:
            raise TelegramError("?붾젅洹몃옩 ?ㅼ젙(?좏겙/chat_id)???놁뒿?덈떎.")

        results = []

        for chunk in split_message(text):
            results.append(
                self._request(
                    "sendMessage",
                    json_body={
                        "chat_id": self.config.chat_id,
                        "text": chunk,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                )
            )

        self.sent.append(("message", len(results)))
        return results

    def send_photo(self, photo, caption=""):
        """李⑦듃 ?대?吏瑜?罹≪뀡怨??④퍡 蹂대깄?덈떎."""
        if not self.config.configured:
            raise TelegramError("?붾젅洹몃옩 ?ㅼ젙(?좏겙/chat_id)???놁뒿?덈떎.")

        if isinstance(photo, (str, Path)):
            path = Path(photo)

            if not path.is_file():
                raise TelegramError(f"李⑦듃 ?뚯씪???놁뒿?덈떎: {path.name}")

            payload = (path.name, path.read_bytes(), "image/png")
        else:
            payload = ("chart.png", bytes(photo), "image/png")

        result = self._request(
            "sendPhoto",
            data={
                "chat_id": self.config.chat_id,
                "caption": caption[:1024],
                "parse_mode": "HTML",
            },
            files={"photo": payload},
        )

        self.sent.append(("photo", 1))
        return result


def photo_caption(row):
    """李⑦듃 ?ъ쭊??遺숈씪 吏㏃? 罹≪뀡."""
    name = esc(row.get("醫낅ぉ紐?, "?"))
    signal = esc(row.get("?좏샇") or "?좏샇 ?놁쓬")
    price = format_price(row.get("醫낃?"))
    per = format_per(row.get("PER"))
    day = esc(row.get("?좏샇??) or "")

    caption = f"<b>{name}</b> ??{signal}\n醫낃? {price}??

    if per != "-":
        caption += f" 쨌 PER {per}"

    if day:
        caption += f"\n?좏샇??{day}"

    return caption[:1024]


# =========================================================
# 諛곗튂 ?곕룞
# =========================================================

def notify_daily(
    records,
    run_date=None,
    base_dir=None,
    config=None,
    send_photos=True,
    notifier=None,
):
    """
    諛곗튂 寃곌낵瑜??붾젅洹몃옩?쇰줈 蹂대깄?덈떎.

    Returns:
        dict ??{"sent": bool, "messages": int, "photos": int,
                "error": str|None, "skipped": str|None}
    """
    result = {
        "sent": False,
        "messages": 0,
        "photos": 0,
        "error": None,
        "skipped": None,
    }

    config = config or TelegramConfig()

    if not config.configured:
        result["skipped"] = "?붾젅洹몃옩 ?ㅼ젙???놁뒿?덈떎."
        return result

    notifier = notifier or TelegramNotifier(config)

    text = build_summary(records, run_date=run_date)

    try:
        sent_messages = notifier.send_message(text)
        result["messages"] = len(sent_messages)
        result["sent"] = True

    except Exception as error:
        result["error"] = str(error)
        return result

    # ?좏샇媛 諛쒖깮??醫낅ぉ??李⑦듃瑜?理쒕? N??泥⑤?
    if send_photos and config.max_photos > 0:
        candidates = [
            row for row in records or []
            if row.get("?곹깭") == "?꾨즺"
            and row.get("?좏샇") in (BUY_LABEL, SELL_LABEL)
            and row.get("李⑦듃")
        ]

        for row in candidates[: config.max_photos]:
            path = (Path(base_dir) if base_dir else Path(".")) / str(
                row["李⑦듃"]
            )

            try:
                notifier.send_photo(path, photo_caption(row))
                result["photos"] += 1

            except Exception as error:
                logger.warning(
                    "李⑦듃 ?꾩넚 ?ㅽ뙣(%s): %s",
                    row.get("醫낅ぉ紐?),
                    error,
                )

    return result
