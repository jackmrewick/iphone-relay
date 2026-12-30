"""Read-only collectors. Credentials are supplied by the scheduler."""

import os, datetime
from urllib.parse import quote
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from engine import listing, parse
import storage, alerts, re

session = requests.Session()
session.mount(
    "https://",
    HTTPAdapter(
        max_retries=Retry(
            total=2,
            backoff_factor=1,
            status_forcelist=[500, 502, 503, 504],
            respect_retry_after_header=False,
        )
    ),
)


def ebay():
    zipcode = os.getenv("ZIP_CODE") or "07470"
    if not re.fullmatch(r"[0-9]{5}", zipcode):
        raise ValueError()
    r = session.post(
        "https://api.ebay.com/identity/v1/oauth2/token",
        auth=(os.environ["EBAY_CLIENT_ID"], os.environ["EBAY_CLIENT_SECRET"]),
        data={
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
        timeout=20,
    )
    r.raise_for_status()
    headers = {
        "Authorization": "Bearer " + r.json()["access_token"],
        "X-EBAY-C-MARKETPLACE-ID": "EBAY_US",
        "X-EBAY-C-ENDUSERCTX": "contextualLocation="
        + quote("country=US,zip=" + (os.getenv("ZIP_CODE") or "07470"), safe=""),
    }
    out = {}
    for offset in range(0, 200 * min(10, max(1, int(os.getenv("PAGES") or 3))), 200):
        params = dict(
            q="iphone",
            category_ids="9355",
            sort="newlyListed",
            filter="buyingOptions:{FIXED_PRICE},itemLocationCountry:US,deliveryCountry:US,deliveryPostalCode:"
            + zipcode,
            limit=200,
            offset=offset,
        )
        r = session.get(
            "https://api.ebay.com/buy/browse/v1/item_summary/search",
            headers=headers,
            params=params,
            timeout=25,
        )
        r.raise_for_status()
        page = r.json()
        for x in page.get("itemSummaries", []):
            if x.get("price", {}).get("currency") != "USD" or "itemGroupHref" in x:
                continue
            if not x.get("shippingOptions"):
                continue
            costs = [
                float(s["shippingCost"]["value"])
                for s in x.get("shippingOptions", [])
                if s.get("shippingCost", {}).get("currency") == "USD"
            ]
            seller = x.get("seller", {})
            try:
                end = (
                    int(datetime.datetime.fromisoformat(x["itemEndDate"]).timestamp())
                    if x.get("itemEndDate")
                    else 0
                )
                d = listing(
                    "eBay",
                    x["title"],
                    x["itemWebUrl"],
                    x["price"]["value"],
                    min(costs, default=None),
                    x.get("condition", ""),
                    seller=f"Feedback {seller.get('feedbackPercentage','?')}% · {seller.get('feedbackScore','?')} ratings",
                    end=end,
                )
                out[d["url"]] = d
            except (ValueError, KeyError):
                continue
        if not page.get("next"):
            break
    return list(out.values())


def facebook():
    url = os.environ["FACEBOOK_FEED_URL"]
    if not url.startswith("https://"):
        raise ValueError()
    headers = {}
    if os.getenv("FEED_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["FEED_TOKEN"]
    with session.get(
        url, headers=headers, timeout=25, allow_redirects=False, stream=True
    ) as r:
        r.raise_for_status()
        if r.status_code != 200:
            raise ValueError()
        data = r.raw.read(5000001, decode_content=True)
        if len(data) > 5000000:
            raise ValueError()
        items = parse(data)
        if any(d["source"] != "Facebook" for d in items):
            raise ValueError()
        return items


def main():
    if not os.getenv("DATABASE_URL") and not os.getenv("LOCAL_SCAN"):
        raise SystemExit("Set DATABASE_URL for persistent scans.")
    jobs = {}
    if os.getenv("EBAY_CLIENT_ID"):
        jobs["eBay"] = ebay
    if os.getenv("FACEBOOK_FEED_URL"):
        jobs["Facebook"] = facebook
    if os.getenv("ALERT_GMAIL"):
        jobs["Local email"] = alerts.mailbox
    if not jobs:
        raise SystemExit("Configure at least one source.")
    failed = False
    for name, job in jobs.items():
        try:
            items = job()
            storage.save(items, name)
            print(name, len(items), "records")
        except Exception as err:
            failed = True
            code = (
                err.response.status_code
                if isinstance(err, requests.HTTPError)
                else type(err).__name__
            )
            msg = f"Failed ({code})"
            print(name, msg)
            with storage.connect() as sql:
                storage.report(sql, name, msg)
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
