"""Offline parser for the owner's email. Never opens a link or loads remote content."""

import datetime as dt
import imaplib, os, re, ssl, time
from email import policy
from email.parser import BytesParser
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import unquote
from engine import listing

LINK = re.compile(
    r"https://(?:(?:www|m)\.)?facebook\.com/marketplace/item/(\d{1,30})(?=[/?#\s]|$)",
    re.I,
)


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cards = {}
        self.active = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            match = LINK.search(unquote(attrs.get("href") or ""))
            self.active = match[1] if match else None
            if self.active:
                self.cards.setdefault(self.active, [])
        if self.active and attrs.get("aria-label"):
            self.handle_data(attrs["aria-label"])
        if self.active and tag == "img" and attrs.get("alt"):
            self.handle_data(attrs["alt"])

    def handle_endtag(self, tag):
        if tag == "a":
            self.active = None

    def handle_data(self, text):
        if self.active and text.strip() and text.strip() not in self.cards[self.active]:
            self.cards[self.active].append(text.strip())


def extract(raw, radius=50):
    if len(raw) > 2000000:
        return []
    msg = BytesParser(policy=policy.default).parsebytes(raw)
    part = msg.get_body(preferencelist=("html", "plain"))
    if not part:
        return []
    data = part.get_content()
    parser = Cards()
    if part.get_content_type() == "text/html":
        parser.feed(data)
        parser.close()
    else:
        for line in data.splitlines():
            matches = LINK.findall(line)
            if len(matches) == 1:
                parser.cards[matches[0]] = [line.split("https://")[0]]
    result = []
    for item, bits in parser.cards.items():
        text = " ".join(" ".join(bits).split())
        if (
            len(text) > 350
            or not re.search(r"\biphone", text, re.I)
            or re.search(
                r"shipping only|ships only|per month|/mo\b|down payment", text, re.I
            )
        ):
            continue
        amounts = set(re.findall(r"\$\s*([0-9][0-9,]*(?:\.\d{1,2})?)", text))
        if len(amounts) != 1:
            continue
        miles = set(re.findall(r"\b(\d+(?:\.\d+)?)\s*(?:mi|miles?)\b", text, re.I))
        if len(miles) > 1 or (miles and float(next(iter(miles))) > radius):
            continue
        try:
            d = listing(
                "Facebook",
                text,
                "https://www.facebook.com/marketplace/item/" + item,
                amounts.pop().replace(",", ""),
                0 if miles else None,
            )
        except ValueError:
            continue
        d["seller"] = "Marketplace alert · " + (
            next(iter(miles)) + " mi · confirm local pickup"
            if miles
            else "Distance unknown · verify pickup before ranking"
        )
        result.append(d)
    return result


def mailbox():
    radius = int(os.getenv("FB_RADIUS") or 50)
    now = int(time.time())
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=2)).strftime(
        "%d-%b-%Y"
    )
    found = {}
    with imaplib.IMAP4_SSL(
        "imap.gmail.com", ssl_context=ssl.create_default_context(), timeout=20
    ) as mail:
        mail.login(
            os.environ["ALERT_GMAIL"], os.environ["ALERT_APP_PASSWORD"].replace(" ", "")
        )
        if mail.select("INBOX", readonly=True)[0] != "OK":
            raise RuntimeError()
        ok, ids = mail.uid(
            "search",
            None,
            "SINCE",
            since,
            "SMALLER",
            "2000001",
            "FROM",
            '"facebookmail.com"',
        )
        if ok != "OK":
            raise RuntimeError()
        for uid in ids[0].split()[-50:]:
            ok, rows = mail.uid("fetch", uid, "(BODY.PEEK[])")
            if ok != "OK":
                continue
            raw = next((r[1] for r in rows if isinstance(r, tuple)), None)
            if not raw:
                continue
            heads = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
            if (
                not parseaddr(str(heads["From"]))[1]
                .lower()
                .endswith("@facebookmail.com")
            ):
                continue
            try:
                stamp = parsedate_to_datetime(str(heads["Date"]))
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=dt.timezone.utc)
                seen = int(stamp.timestamp())
            except (ValueError, TypeError, OverflowError):
                continue
            if not now - 86400 < seen <= now:
                continue
            for d in extract(raw, radius):
                d["seen"] = seen
                if d["url"] not in found or seen >= found[d["url"]]["seen"]:
                    found[d["url"]] = d
    return list(found.values())
