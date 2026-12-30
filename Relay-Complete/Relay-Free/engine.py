"""Workbook prices and deliberately conservative first-pass underwriting."""

import csv, io, math, re, time
from urllib.parse import urlsplit
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import posixpath


# Read cached Excel results using only Python's standard library.
def workbook_values(path):
    with ZipFile(path) as archive:

        def xml(name):
            return ET.fromstring(archive.read(name))

        def text_value(node):
            return "".join(t.text or "" for t in node.iterfind(".//{*}t"))

        strings = (
            [text_value(s) for s in xml("xl/sharedStrings.xml").findall("{*}si")]
            if "xl/sharedStrings.xml" in archive.namelist()
            else []
        )
        refs = {
            el.attrib["Id"]: el.attrib["Target"]
            for el in xml("xl/_rels/workbook.xml.rels")
        }
        sheets = {
            el.attrib["name"]: refs[
                el.attrib[
                    "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
                ]
            ]
            for el in xml("xl/workbook.xml").findall(".//{*}sheet")
        }

        def sheet(name):
            name = posixpath.normpath(posixpath.join("xl", sheets[name])).lstrip("/")
            data = {}
            for cell in xml(name).findall(".//{*}sheetData/{*}row/{*}c"):
                kind = cell.get("t")
                val = cell.findtext("{*}v")
                if kind == "inlineStr":
                    val = text_value(cell)
                elif kind == "s" and val:
                    val = strings[int(val)]
                data[cell.get("r")] = val
            return data

        def num(v):
            if not v:
                raise ValueError(
                    "Open iPhone-Resale.xlsx in Excel, recalculate formulas and save it."
                )
            n = float(v)
            if not math.isfinite(n) or n < 0:
                raise ValueError("Invalid workbook amount")
            return int(n) if n.is_integer() else n

        resale = sheet("Resale")
        settings = sheet("Settings")
        columns = "EFGHIJKLM"
        labels = [resale[col + "7"] for col in columns]
        values = {}
        for row in range(8, 100):
            key = (resale[f"B{row}"], resale[f"C{row}"])
            values[key] = {
                label: num(resale.get(f"{col}{row}"))
                for col, label in zip(columns, labels)
            }
        return labels, values, [num(settings.get(f"C{i}")) for i in range(6, 10)]


grades, prices, (target, fees, shipping, other) = workbook_values(
    Path(__file__).with_name("iPhone-Resale.xlsx")
)
models = list(dict.fromkeys(k[0] for k in prices))
defaults = dict(
    target=target, fees=fees, shipping=shipping, other=other, local=0.90, tax=0.0
)
patterns = {
    m: re.compile(r"\b" + re.escape(m.lower()).replace(r"\ ", r"\s*") + r"\b")
    for m in sorted(models, key=len, reverse=True)
}


def identify(title):
    t = re.sub("[^a-z0-9]+", " ", title.lower())
    t = t.replace("1024gb", "1tb").replace("2048gb", "2tb")
    m = next((m for m, p in patterns.items() if p.search(t)), None)
    sizes = set(
        a + " " + b.upper()
        for a, b in re.findall(r"\b(32|64|128|256|512|1024|2048|1|2)\s*(gb|tb)\b", t)
    )
    if (
        len(sizes) != 1
        or len(re.findall(r"iphone\s*(?:\d|air)", t)) != 1
        or (
            m
            and (
                "pro" in t.split()
                or "max" in t.split()
                or "plus" in t.split()
                or "mini" in t.split()
            )
            and any(
                w in t.split() and w not in m.lower()
                for w in ("pro", "max", "plus", "mini")
            )
        )
        or re.search(
            r"\b(?:lot|bundle|choose|choice|select|various|replica|dummy|box only|screen protector|case for|replacement|multiple|screen only|housing only|box and accessories only|lcd only|clone|your choice)\b|\d+\s*[/|]\s*\d+",
            title.lower(),
        )
    ):
        return None
    k = m, sizes.pop()
    return k if k in prices else None


def grade(title, condition=""):
    t = title.lower() + " " + condition.lower()
    if re.search(r"parts|no power|water damage|liquid damage|doesn.t turn on|as.is", t):
        return "Parts"
    if re.search(
        r"faulty|broken|not work|issue|defect|bad lcd|dead pixel|no face|black spot", t
    ):
        return "Faulty"
    if re.search("crack|shatter|damage", t):
        if "back" in t and not re.search("front|screen|display", t):
            return "Back crack"
        if re.search("front|screen", t) and "back" not in t:
            return "Front crack"
        return "Parts"
    if re.search(
        r"weak battery|service battery|\b[1-7]\d\s*%\s*(?:bh|battery)|(?:battery(?: health)?|bh)\s*:?\s*[1-7]\d%",
        t,
    ):
        return "Weak battery"
    if re.search(r"\bfair\b|scratch|dent|wear|poor", t):
        return "Fair"
    if re.search(r"\bsealed\b", t) and "unsealed" not in t:
        return "Sealed"
    if re.search(r"\bmint\b|like new|excellent", t):
        return "Mint"
    if re.search(r"\bgood\b", t):
        return "Good"
    return "Fair"


def risk(title):
    t = title.lower()
    if re.search(
        r"icloud|activation lock|blacklist|bad (?:esn|imei)|lost mode|stolen|mdm|financed|unpaid|passcode|\blocked\b|forbidden",
        t,
    ):
        return "Lock / ownership language"
    if re.search(
        r"\b(?:read|check description|for repair|bypass|not unlocked|demo|no returns|untested|unknown)\b",
        t,
    ):
        return "Check description"
    if re.search(r"\b(?:unlocked|sim free|sim-free)\b", t) is None:
        return "Carrier status unknown"
    return ""


def money(value):
    v = float(value)
    if not math.isfinite(v) or not 0 <= v <= 100000:
        raise ValueError()
    return v


def listing(source, title, url, price, ship=None, condition="", g="", seller="", end=0):
    host = "facebook.com" if source == "Facebook" else "ebay.com"
    u = urlsplit(url)
    if (
        source not in ("Facebook", "eBay")
        or u.scheme != "https"
        or u.netloc not in (host, "www." + host, "m." + host)
        or not u.path.startswith(
            "/marketplace/item/" if source == "Facebook" else "/itm/"
        )
        or not title.strip()
        or not money(price)
        or g
        and g not in grades
    ):
        raise ValueError("Invalid listing")
    item_id = u.path.rstrip("/").split("/")[-1]
    if not re.fullmatch(r"[0-9]{1,30}", item_id):
        raise ValueError("Expected numeric listing ID")
    path = ("/marketplace/item/" if source == "Facebook" else "/itm/") + item_id
    return dict(
        source=source,
        title=title.strip()[:350],
        url="https://www." + host + path,
        price=money(price),
        ship=None if ship in ("", None) else money(ship),
        condition=condition,
        g=g,
        seller=seller,
        seen=int(time.time()),
        end=end,
    )


header = "source,title,url,price,shipping,grade"


def parse(data):
    reader = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
    if reader.fieldnames != header.split(","):
        raise ValueError("Check CSV header")
    out = []
    for i, r in enumerate(reader, 2):
        try:
            if i > 5001 or None in r or None in r.values():
                raise ValueError()
            out.append(
                listing(
                    r["source"],
                    r["title"],
                    r["url"],
                    r["price"],
                    r["shipping"],
                    g=r["grade"],
                )
            )
        except Exception:
            raise ValueError(f"Check CSV line {i} or 5,000 row limit") from None
    return out


def evaluate(d, c=defaults, key=None, g=None, repair=0, base=None, verified=False):
    key = key or identify(d["title"])
    if not key:
        return None
    g = g or d["g"] or grade(d["title"], d["condition"])
    value = prices[key][g] if base is None else base
    warning = risk(d["title"]) if not verified else ""
    warning = d.get("review_flag") or warning
    if d["ship"] is None:
        warning = "Missing delivery cost"
    if d["price"] < 0.25 * value and not verified:
        warning = "Unusually low ask"
    cost = (d["price"] + (d["ship"] or 0)) * (1 + c["tax"]) + repair + c["other"]
    local = value * c["local"]
    sw = value * (1 - c["fees"]) - c["shipping"] if g in grades[:4] else None
    route = "Swappa" if sw is not None and sw > local else "Facebook"
    net = sw if route == "Swappa" else local
    profit = net - cost
    roi = profit / cost
    score = (
        1
        if profit <= 0
        else max(
            1, round(60 * min(1, profit / (2 * c["target"])) + 40 * min(1, roi / 0.4))
        )
    )
    if warning or g in grades[4:]:
        score = min(39, score)
    cap = math.floor(
        ((net - repair - c["other"] - c["target"]) / (1 + c["tax"]) - (d["ship"] or 0))
        + 1e-8
    )
    return dict(
        model=key[0],
        storage=key[1],
        grade=g,
        score=score,
        profit=profit,
        roi=roi,
        cap=cap,
        route=route,
        facebook=local - cost,
        swappa=None if sw is None else sw - cost,
        cost=cost,
        value=value,
        warning=warning or ("Damage / battery" if g in grades[4:] else ""),
    )
