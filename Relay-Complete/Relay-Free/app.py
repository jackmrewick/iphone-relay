import os, time, hmac, sys
from pathlib import Path

here = str(Path(__file__).resolve().parent)
if sys.path[0] != here:
    sys.path.insert(0, here)

import streamlit as st
import pandas as pd
import engine as e
import storage as db
import alerts
import desk, relay_ai

st.set_page_config(page_title="Relay • iPhone deals", page_icon="📲", layout="wide")
st.markdown(
    """<style>
.block-container{max-width:1390px;padding-top:2.2rem}
h1,h2,h3{letter-spacing:-.04em}
.hero{background:linear-gradient(110deg,#102842,#173956 68%,#105952);color:white;padding:24px 30px;border-radius:18px;margin-bottom:18px}
.hero b{font-size:32px;letter-spacing:-1.3px}
.hero small{color:#84efc4;font-weight:700;letter-spacing:2px}
.hero div{color:#daeaef;font-size:15px}
[data-testid=stMetric]{background:white;border:1px solid #dfe7ed;border-radius:14px;padding:14px 18px}
[data-testid=stMetricValue]{font-weight:650;letter-spacing:-1px}
</style>""",
    unsafe_allow_html=True,
)


def hero(title, detail):
    st.markdown(
        f'<section class="hero"><small>◉ &nbsp; RELAY &nbsp; / &nbsp; PRIVATE</small><br><b>{title}</b><div>{detail}</div></section>',
        unsafe_allow_html=True,
    )


try:
    secret = st.secrets.get("APP_PASSWORD", os.getenv("APP_PASSWORD", ""))
except FileNotFoundError:
    secret = os.getenv("APP_PASSWORD", "")
if len(secret) < 20:
    st.error("Set APP_PASSWORD to at least 20 characters in Streamlit Secrets.")
    st.stop()


def login():
    if hmac.compare_digest(st.session_state.pw.encode(), secret.encode()):
        st.session_state.until = time.time() + 8 * 3600
    else:
        time.sleep(1)
        st.session_state.failed = True
    del st.session_state.pw


if st.session_state.get("until", 0) < time.time():
    with st.columns([1, 2, 1])[1]:
        hero(
            "iPhone deal desk · Build 2.2",
            "Sign in to review your watchlist and resale estimates.",
        )
        with st.form("login"):
            st.text_input("Private password", type="password", key="pw")
            st.form_submit_button(
                "Unlock dashboard",
                on_click=login,
                type="primary",
                width="stretch",
            )
        if st.session_state.pop("failed", False):
            st.error("Password incorrect.")
    st.stop()


def age(t):
    m = max(0, int((time.time() - t) / 60))
    return "just now" if not m else f"{m}m ago" if m < 60 else f"{m//60}h {m%60}m ago"


def cash(v):
    return "—" if v is None else f"${v:,.2f}" if v >= 0 else f"−${-v:,.2f}"


def demo():
    examples = [
        ("15 Pro 256GB unlocked good", 330),
        ("14 Plus 128GB unlocked", 165),
        ("16 Pro Max 512GB unlocked mint", 615),
        ("13 128GB unlocked good", 130),
        ("15 128GB cracked screen", 85),
        ("16 256GB unlocked good", 420),
        ("14 Pro 256GB unlocked good", 215),
        ("12 Mini 64GB unlocked fair", 128),
        ("15 Pro unlocked", 300),
    ]
    return [
        dict(
            e.listing(
                "Facebook" if i % 2 == 0 else "eBay",
                "iPhone " + s,
                (
                    "https://www.facebook.com/marketplace/item/"
                    if i % 2 == 0
                    else "https://www.ebay.com/itm/"
                )
                + str(i),
                p,
                0 if i % 2 == 0 else 8,
            ),
            seen=int(time.time()) - i * 163,
            status="Inbox",
        )
        for i, (s, p) in enumerate(examples)
    ]


with st.sidebar:
    st.subheader("◉  Relay")
    page = st.radio(
        "Workspace",
        [
            "Deal board",
            "AI desk",
            "Add listings",
            "Price check",
            "Price book",
            "Scanner",
        ],
        label_visibility="collapsed",
    )
    sample = st.toggle("Sample data", value=False)
    st.divider()
    st.markdown("**Deal assumptions**")
    c = dict(e.defaults)
    c["target"] = st.number_input("Profit target ($)", 1, 5000, int(e.target))
    c["tax"] = (
        st.number_input("Purchase tax (%)", 0.0, 30.0, 0.0, 0.1, format="%.3f") / 100
    )
    c["other"] = st.number_input("Other costs ($)", 0.0, 5000.0, float(e.other))
    c["local"] = st.slider("Local sale · % of book", 40, 120, 90) / 100
    with st.expander("Swappa costs"):
        c["fees"] = (
            st.number_input("Total selling fees (%)", 0.0, 50.0, e.fees * 100, 0.1)
            / 100
        )
        c["shipping"] = st.number_input(
            "Outbound shipping ($)", 0.0, 500.0, float(e.shipping)
        )
    st.caption(
        "Session settings · USD. Set tax before relying on profit. Avoid counting costs twice."
    )
    if st.button("Sign out"):
        st.session_state.clear()
        st.rerun()
if sample:
    st.info(
        "Sample mode · Fictional listings only. Turn off Sample data for saved listings."
    )
elif not os.getenv("DATABASE_URL"):
    st.warning(
        "Local storage only. Cloud restarts can erase data. Connect Postgres before using scheduled scans."
    )


def compare(d, x):
    st.markdown("#### " + x["model"] + " · " + x["storage"] + " · " + x["grade"])
    st.text(d["title"])
    if x["warning"]:
        st.warning(x["warning"] + " · Verify before relying on estimates.")
    cols = st.columns(4)
    for col, label, val in zip(
        cols,
        ["All-in cost", "Facebook profit", "Swappa profit", "Max ask for target"],
        [x["cost"], x["facebook"], x["swappa"], x["cap"]],
    ):
        col.metric(label, "Pass" if label.startswith("Max") and val < 1 else cash(val))
    st.caption(
        f"Book {cash(x['value'])}  ·  Ask {cash(d['price'])}  ·  Inbound {cash(d['ship'])}  ·  Best return {x['roi']:.1%}  ·  Score {x['score']}/100"
    )
    st.caption(
        "Check IMEI, payoff, activation, carrier, battery, cameras, Face ID and glass. Confirm price, shipping and availability on the original listing."
    )


def actions(d):
    if sample:
        return
    a, b, h, i = st.columns(4)
    a.link_button("Open listing ↗", d["url"], type="primary")
    for col, s in zip([b, h, i], ["Saved", "Hidden", "Inbox"]):
        if col.button(
            {"Saved": "Save", "Hidden": "Hide", "Inbox": "Restore"}[s],
            disabled=d["status"] == s,
        ):
            desk.change(d["url"], s)
            st.rerun()


def snapshot():
    try:
        return db.fetch()
    except Exception as exc:
        st.error(db.diagnosis(exc))
        st.stop()


def status(notes):
    if not notes:
        st.caption("No scans yet. Open Scanner for setup details.")
    for k, (when, msg) in notes.items():
        line = f"{k}  ·  {msg}  ·  {age(when)}"
        if "Failed" in msg or (k != "Import" and time.time() - when > 4500):
            st.warning(line)
        else:
            st.caption(line)


@st.fragment(run_every="120s")
def board():
    if st.session_state.get("until", 0) < time.time():
        st.rerun(scope="app")
    items, notes = (demo(), {}) if sample else snapshot()
    hero(
        "iPhone deal board",
        "Compare local and Swappa profits • 24h feed + reviewed imports • USD",
    )
    if not sample:
        records = desk.files()
        items = relay_ai.merged(items, records)
        desk.board_review(records, c)
        status(notes)
    if not items:
        st.info(
            "No ranked listings yet. Verify any Local review entries above or add a listing."
        )
        return
    a, b, h = st.columns([2, 2, 3])
    view = a.selectbox("Show", ["Inbox", "Saved", "Hidden", "Needs details"])
    source = b.selectbox("Source", ["All sources", "Facebook", "eBay"])
    query = h.text_input("Search titles", placeholder="Try 15 Pro or 256GB").lower()
    ranked = []
    missing = []
    for d in items:
        if (
            source != "All sources"
            and d["source"] != source
            or query not in d["title"].lower()
        ):
            continue
        x = e.evaluate(d, c)
        if not x or d["ship"] is None:
            if d["status"] != "Hidden" or view == "Hidden":
                missing.append(d)
            if view == "Hidden" and d["status"] == "Hidden":
                ranked.append((d, None))
        elif d["status"] == view:
            ranked.append((d, x))
    if view == "Needs details" or view == "Hidden":
        choices = missing if view == "Needs details" else [d for d, x in ranked]
        st.caption(
            "Missing or ambiguous model, capacity or shipping stays unranked. Use Price check to model a verified configuration or Add listings to re-enter the same URL."
        )
        if choices:
            d = choices[
                st.selectbox(
                    "Listing",
                    range(len(choices)),
                    format_func=lambda j: choices[j]["title"]
                    + " · "
                    + cash(choices[j]["price"]),
                )
            ]
            st.text(d["title"])
            st.write("Inbound delivery", cash(d["ship"]))
            if (
                not sample
                and d["source"] == "Facebook"
                and d["ship"] is None
                and e.identify(d["title"])
            ):
                if st.button("I verified local pickup within range · $0 shipping"):
                    db.save(
                        [
                            dict(
                                d,
                                ship=0,
                                seen=int(time.time()),
                                seller="Local pickup confirmed",
                            )
                        ],
                        "Import",
                    )
                    st.rerun()
            actions(d)
        else:
            st.info("Nothing here.")
        return
    a, b, h, i = st.columns(4)
    minimum = a.slider("Minimum score", 1, 100, 1)
    budget = b.number_input("Max asking price ($)", 1, 100000, 2000)
    order = h.selectbox("Order by", ["Score", "Profit", "Return", "Newest"])
    clean = i.checkbox("Exclude flagged", True)
    if clean:
        flags = sum(bool(x["warning"]) for d, x in ranked)
        if flags:
            st.caption(
                f"{flags} flagged listings excluded. Uncheck Exclude flagged to review them."
            )
    hits = [
        (d, x)
        for d, x in ranked
        if x["score"] >= minimum
        and d["price"] <= budget
        and (not clean or not x["warning"])
    ]
    hits.sort(
        key=lambda z: dict(
            Score=z[1]["score"],
            Profit=z[1]["profit"],
            Return=z[1]["roi"],
            Newest=z[0]["seen"],
        )[order],
        reverse=True,
    )
    for col, label, val in zip(
        st.columns(4),
        ["Matches", "At target", "Best profit", "Needs details"],
        [
            len(hits),
            sum(x["profit"] >= c["target"] for d, x in hits),
            cash(max((x["profit"] for d, x in hits), default=None)),
            len(missing),
        ],
    ):
        col.metric(label, val)
    if not hits:
        st.info(
            "No matches. Try clearing filters, unchecking Exclude flagged or choosing Needs details."
        )
        return
    st.caption(
        "Select a row to see both routes. Grades are inferred unless supplied. Seen means last retrieved, not posting time."
    )
    frame = pd.DataFrame(
        [
            dict(
                Score=x["score"],
                Phone=x["model"] + " · " + x["storage"],
                Grade=x["grade"],
                Buy=d["source"],
                Ask=d["price"],
                Sell=x["route"],
                Profit=x["profit"],
                ROI=round(x["roi"] * 100),
                Seen=age(d["seen"]),
                Flag=x["warning"],
            )
            for d, x in hits
        ]
    )
    selection = st.dataframe(
        frame,
        hide_index=True,
        width="stretch",
        height=min(388, 38 + 35 * len(frame)),
        selection_mode="single-row",
        on_select="rerun",
        column_config={
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=100, format="%d"
            ),
            "Ask": st.column_config.NumberColumn(format="$%.2f"),
            "Profit": st.column_config.NumberColumn(format="$%.2f"),
            "ROI": st.column_config.NumberColumn(format="%d%%"),
        },
    )
    row = next(iter(selection.selection.rows), 0)
    d, x = hits[min(row, len(hits) - 1)]
    with st.container(border=True):
        compare(d, x)
        if d["seller"]:
            st.text(d["seller"])
        actions(d)
    st.download_button(
        "Export filtered estimates", frame.to_csv(index=False), "estimates.csv"
    )


if page == "Deal board":
    board()
elif page == "AI desk":
    hero("AI desk", "Import a phone • Review the numbers • Research the market")
    if sample:
        st.stop()
    try:
        desk.render(c, snapshot)
    except relay_ai.Problem as issue:
        st.warning(str(issue))
elif page == "Add listings":
    hero(
        "Add listings",
        "One phone per row • Reusing a listing URL refreshes its details",
    )
    if sample:
        st.stop()
    with st.expander("Test or import Facebook alert emails (.eml)"):
        st.caption(
            "Use original Marketplace alerts only. The app reads listing links and text without fetching pages. No email is saved in the database."
        )
        radius = st.number_input("Maximum distance in miles", 1, 250, 50)
        files = st.file_uploader(
            "Email files under 2 MB", type=["eml"], accept_multiple_files=True
        )
        if files:
            found = {}
            for f in files:
                try:
                    found.update(
                        {d["url"]: d for d in alerts.extract(f.getvalue(), radius)}
                    )
                except Exception:
                    st.warning("One alert could not be parsed.")
            if found:
                st.dataframe(
                    [
                        {"Title": d["title"], "Ask": d["price"], "Pickup": d["seller"]}
                        for d in found.values()
                    ]
                )
                if st.button("Import these alerts"):
                    db.save(list(found.values()), "Import")
                    st.success(
                        "Imported. Check Needs details for missing distances or storage."
                    )
            else:
                st.warning(
                    "No compatible item links with a single price in range. Do not enable automated email scans until a real sample works."
                )
    with st.form("add"):
        src = st.selectbox("Source", ["Facebook", "eBay"])
        title = st.text_input(
            "Title including model, storage and carrier",
            placeholder="iPhone 15 Pro 256GB unlocked",
        )
        url = st.text_input(
            "Full listing URL",
            placeholder="https://www.facebook.com/marketplace/item/…",
        )
        a, b, h = st.columns(3)
        ask = a.number_input("Ask ($)", 0.0, 100000.0)
        ship = b.number_input("Inbound ($)", 0.0, 100000.0)
        grade = h.selectbox("Condition", ["Infer"] + e.grades)
        if st.form_submit_button("Save listing", type="primary"):
            try:
                d = e.listing(
                    src, title, url, ask, ship, g="" if grade == "Infer" else grade
                )
                db.save([d], "Import")
                st.success(
                    "Saved to board."
                    if e.identify(title)
                    else "Saved under Needs details."
                )
            except ValueError:
                st.error(
                    "Check title, positive price and full Facebook Marketplace or eBay item URL."
                )
    st.subheader("Bulk import")
    st.code(
        e.header
        + "\nFacebook,iPhone 15 128GB unlocked,https://www.facebook.com/marketplace/item/123456,190,0,Good"
    )
    st.download_button("CSV template", e.header + "\n", "listings.csv")
    file = st.file_uploader("UTF-8 CSV · up to 5,000 rows", type="csv")
    if file and st.button("Import CSV"):
        try:
            items = e.parse(file.getvalue())
            db.save(items, "Import")
            st.success(f"Processed {len(items)} listings.")
        except ValueError as err:
            st.error(str(err))
elif page == "Price check":
    hero(
        "Price check",
        "Try an offer, repair or updated resale quote without changing saved listings.",
    )
    a, b, h = st.columns(3)
    m = a.selectbox("Model", e.models, e.models.index("iPhone 15"))
    size = b.selectbox("Capacity", [s for phone, s in e.prices if phone == m])
    g = h.selectbox("Expected resale condition", e.grades, 2)
    p = a.number_input("Ask ($)", 1.0, 100000.0, 200.0)
    ship = b.number_input("Inbound ($)", 0.0, 100000.0)
    repair = h.number_input("Repair ($)", 0.0, 100000.0)
    base = st.number_input(
        "Resale benchmark ($)",
        0.0,
        100000.0,
        float(e.prices[m, size][g]),
        key=m + size + g,
    )
    d = dict(
        price=p,
        ship=ship,
        title="Hypothetical · assumes clear ownership and unlocked device",
    )
    compare(d, e.evaluate(d, c, (m, size), g, repair, base, True))
elif page == "Price book":
    hero("Price book", "Workbook snapshot • December 30, 2026 • USD before fees")
    st.dataframe(
        pd.DataFrame(
            [dict(Model=m, Storage=s, **vals) for (m, s), vals in e.prices.items()]
        ),
        hide_index=True,
        height=520,
    )
    st.write(
        "Score = up to 60 points for profit at twice the target, plus up to 40 points for 40% return on all-in cost. Losses score 1. Flagged phones cap at 39. This ranks estimates, not likelihood of a sale."
    )
    st.write(
        "Local sale assumes cash with no selling fee. Swappa is modeled only for sealed through fair. Battery and damage cases need separate review. Generic used phones default to fair. See README for assumptions."
    )
else:
    hero("Scanner", "Scheduled retrieval • No seller contact, bidding or purchasing")
    status(snapshot()[1])
    st.write(
        "The board refreshes every two minutes while open. The separate GitHub workflow requests new listings at minutes 13 and 43 each hour. Check Actions for delays and failures."
    )
    st.write(
        "eBay uses approved production Browse credentials. Facebook can use compatible local email alerts or an authorized CSV feed. Test emails under Add listings. No automatic connection is implied by an empty history."
    )
    st.link_button(
        "Browse Facebook manually ↗",
        "https://www.facebook.com/marketplace/search/?query=iphone",
    )
