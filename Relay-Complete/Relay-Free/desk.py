import re, os, time, uuid
import streamlit as st
import engine as e
import storage as db
import relay_ai as ai
import daily


def key():
    return ai.credential()


def files():
    try:
        return ai.read_files()
    except Exception as exc:
        st.error(db.diagnosis(exc))
        st.stop()


def update(url, rec):
    try:
        ai.keep(url, rec)
    except Exception as exc:
        st.error(db.diagnosis(exc))
        st.stop()


def change(url, status):
    rec = files().get(url, {})
    if rec.get("approved"):
        rec["approved"]["status"] = status
        update(url, rec)
    else:
        db.mark(url, status)


def review(url, rec, c):
    source, url = ai.canonical(url)
    st.link_button("Open original listing ↗", url)
    fields = rec.get("fields")
    if not fields:
        st.info("Link saved. Use Import with this URL to attach listing evidence.")
        st.code(url)
        return
    st.caption(
        "Evidence · "
        + rec["origin"]
        + " · "
        + time.strftime("%b %d, %Y · %H:%M UTC", time.gmtime(rec["updated"]))
    )
    if rec.get("approved") and rec.get("pending"):
        st.warning(
            "Your previous review remains on the board until you approve this revision."
        )
    if rec.get("origin") in ("Search index", "Public search"):
        st.warning(
            "Search results can be outdated. Check this exact listing before approving."
        )
    st.dataframe(
        [
            {"Field": name.replace("_", " ").title(), "Draft details": fields[name]}
            for name in ai.details + ["ownership_warning"]
        ],
        hide_index=True,
        width="stretch",
        height=247,
    )
    if fields["ownership_warning"] == "Warning":
        st.warning("Ownership or fraud concern. This phone will remain flagged.")
    st.caption(
        "Edit the draft. Use zero inbound cost only for confirmed free delivery or pickup. Blank values stay unranked."
    )
    prefix = rec["rev"]
    a, b = st.columns(2)
    options = [ai.unknown, *ai.configuration]
    phone = a.selectbox(
        "Model and storage",
        options,
        index=options.index(fields["phone"]),
        key=prefix + "phone",
    )
    grades = [ai.unknown, *e.grades]
    grade = b.selectbox(
        "Condition", grades, index=grades.index(fields["grade"]), key=prefix + "grade"
    )
    a, b, h = st.columns(3)
    ask = a.number_input("Ask ($)", 0.0, 100000.0, fields["ask"], key=prefix + "ask")
    ship = b.number_input(
        "Inbound ($)", 0.0, 100000.0, fields["shipping"], key=prefix + "ship"
    )
    networks = [ai.unknown, "Unlocked", "Locked"]
    network = h.selectbox(
        "Carrier lock",
        networks,
        index=networks.index(fields["network"]),
        key=prefix + "network",
    )
    if phone == ai.unknown or grade == ai.unknown or not ask or ship is None:
        st.info(
            "Fill in model, capacity, grade, ask and delivery cost to preview a score."
        )
        return
    model, size = ai.configuration[phone]
    d = e.listing(
        source,
        f"{model} {size} {network}",
        url,
        ask,
        ship,
        g=grade,
        seller="Reviewed import · check availability and ownership",
    )
    d["status"] = rec.get("approved", {}).get("status", "Inbox")
    if fields["ownership_warning"] == "Warning":
        d["review_flag"] = "Review ownership / financing"
    x = e.evaluate(d, c)
    a, b, h = st.columns(3)
    a.metric("Score", str(x["score"]) + "/100")
    b.metric(x["route"] + " profit", f"${x['profit']:.2f}")
    h.metric("Max offer", f"${x['cap']}" if x["cap"] > 0 else "Pass")
    if x["warning"]:
        st.warning(x["warning"])
    confirmed = st.checkbox(
        "I checked the listing details and pickup or delivery terms.", key=prefix + "ok"
    )
    if st.button(
        "Approve and add to Deal board", type="primary", disabled=not confirmed
    ):
        fields.update(phone=phone, grade=grade, network=network, ask=ask, shipping=ship)
        rec.update(approved=d, pending=False, rev=uuid.uuid4().hex)
        update(url, rec)
        st.success(
            "Saved to Deal board · "
            + d["status"]
            + ". Uncheck Exclude flagged if necessary."
        )


def render(c, snapshot):
    free = ai.provider() == "gemini"
    if free:
        st.caption(
            "Gemini 3.1 Flash-Lite  •  "
            + ("Key set" if key() else "Key missing")
            + "  /  Tavily search  •  "
            + ("Key set" if os.getenv("TAVILY_API_KEY") else "Optional key missing")
        )
        st.info(
            "Use unbilled free-tier accounts. Relay cannot check billing status. Google may use free inputs for improvement and human review. Remove names, contact details, IDs, faces and all sensitive information before sending."
        )
    else:
        st.warning("Paid OpenAI mode is selected. API and search charges may apply.")
    if not key():
        st.info(
            "Add "
            + ("GEMINI_API_KEY" if free else "OPENAI_API_KEY")
            + " in Streamlit Secrets. Link saving works without a key."
        )
    with st.expander("Test your AI connection"):
        st.caption("One request with fictional data. No search or saved records.")
        if st.button("Test extraction"):
            sample = ai.extract(
                key(),
                "iPhone 15 128GB good unlocked, asking $225 USD. Free local pickup.",
            )
            st.text(str(sample["phone"]) + " / USD " + str(sample["ask"]))
            if sample["phone"] == "iPhone 15 · 128 GB" and sample["ask"] == 225:
                st.success("Extraction passed.")
            else:
                st.warning(
                    "Connected, but check the model and price before relying on results."
                )
    current = files()
    mode = st.radio(
        "AI workspace",
        ["Import", "Local search", "Review library", "Find deals", "Web research"],
        horizontal=True,
        label_visibility="collapsed",
    )
    if mode == "Import":
        st.markdown("### Turn a listing into a review draft")
        st.caption(
            "Try the full item link first. For login-only listings add the description or up to three cropped screenshots. Remove personal details. Each analysis uses API quota."
        )
        url = st.text_input(
            "Listing URL", placeholder="https://www.facebook.com/marketplace/item/…"
        )
        text = st.text_area(
            "Listing text (optional)",
            max_chars=12000,
            placeholder="Paste the title, price and description together.",
        )
        images = st.file_uploader(
            "Screenshots (optional)",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
        )
        lookup = st.checkbox(
            "Allow an indexed search if no evidence is supplied or found in Relay",
            value=True,
        )
        st.caption(
            "Analysis saves the link and extracted fields. Your AI provider processes screenshots and pasted text. Relay saves no raw uploads. Indexed search sends the item URL to the search provider."
        )
        a, b = st.columns(2)
        run = a.button("Analyze listing", type="primary")
        save = b.button("Save link only")
        if run or save:
            if len(images) > 3:
                raise ai.Problem("Use up to three screenshots.")
            src, url = ai.canonical(url)
            rec = current.get(url, {})
            if not rec:
                rec = dict(updated=int(time.time()), pending=True)
                update(url, rec)
            st.session_state.active_url = url
            if run:
                if not key():
                    raise ai.Problem("Link saved. Add the AI key before analysis.")
                with st.spinner("Checking evidence and matching workbook entries…"):
                    origin = "Owner input"
                    if not text.strip() and not images:
                        d = next((r for r in snapshot()[0] if r["url"] == url), None)
                        if d:
                            text = f"{d['title']} · {d['condition']} · Ask USD {d['price']} · Shipping USD {d['ship']}"
                            origin = "Relay scanner"
                        elif lookup:
                            text = ai.indexed(key(), url)
                            origin = "Search index"
                        else:
                            raise ai.Problem(
                                "Link saved. Add listing text or screenshots to continue."
                            )
                    result = ai.extract(key(), text, [f.getvalue() for f in images])
                    rec.update(
                        fields=result,
                        updated=int(time.time()),
                        origin=origin,
                        pending=True,
                        rev=uuid.uuid4().hex,
                    )
                    update(url, rec)
                st.success("Draft saved. Review the extracted fields below.")
            else:
                st.success("Saved to Review library.")
            current = files()
        active = st.session_state.get("active_url")
        if active and active in current:
            try:
                match = ai.canonical(url)[1] == active
            except ai.Problem:
                match = False
            if match:
                review(active, current[active], c)
    elif mode == "Local search":
        discover(current, c)
    elif mode == "Review library":
        st.caption(
            "Your imports remain here beyond the 24-hour feed. Verify old offers before acting."
        )
        if not current:
            st.info("No imported links yet. Start with Import.")
            return

        def label(u):
            rec = current[u]
            f = rec.get("fields", {})
            return (
                ("Draft" if rec["pending"] else "Reviewed")
                + " · "
                + f.get("phone", "Link only")
                + " · "
                + u.split("/")[-1]
            )

        selected = st.selectbox("Saved imports", list(current), format_func=label)
        review(selected, current[selected], c)
    elif mode == "Find deals":
        brief = daily.latest()
        if brief:
            with st.expander("Daily review · " + brief["day"]):
                st.caption(
                    "Snapshot using workbook defaults and zero added purchase tax. Numbers refer to this saved table only."
                )
                st.text(brief["answer"])
                st.dataframe(
                    [{"#": i + 1, **p} for i, p in enumerate(brief["rows"])],
                    hide_index=True,
                )
        else:
            st.caption(
                "Optional daily review is configured separately in GitHub Actions."
            )
        pairs = ai.shortlist(ai.merged(snapshot()[0], current), c)
        st.caption(
            "Top 20 scorable, non-hidden listings. Flagged and older reviewed records can appear. Only the numbered financial summaries below and your question are sent to the AI."
        )
        if not pairs:
            st.info("Approve an import or run a scanner first.")
            return
        st.dataframe(
            [{"#": j + 1, **p} for j, (p, d) in enumerate(pairs)],
            hide_index=True,
            width="stretch",
        )
        q = st.text_input(
            "Ask about these deals",
            max_chars=900,
            placeholder="Which three are worth checking first and why?",
        )
        if st.button("Ask Relay", disabled=not q.strip(), type="primary"):
            response = ai.advise(key(), q, pairs, c["target"])
            j = response["item"]
            picked = (
                pairs[j - 1][1] if type(j) == int and 1 <= j <= len(pairs) else None
            )
            st.session_state.reply = (
                response,
                picked,
                [(p, d["url"]) for p, d in pairs],
                dict(c),
            )
        if "reply" in st.session_state:
            r, d, context, settings = st.session_state.reply
            if context != [(p, x["url"]) for p, x in pairs] or settings != c:
                st.info(
                    "Deals or assumptions changed. Ask again to update the analysis."
                )
            else:
                st.text(r["answer"])
                if d and r["action"] in ["Saved", "Hidden", "Inbox"]:
                    st.text(d["title"])
                    st.link_button("Inspect listing", d["url"])
                    if st.button("Confirm status change to " + r["action"]):
                        change(d["url"], r["action"])
                        del st.session_state.reply
                        st.rerun()
    elif mode == "Web research":
        st.caption(
            "Live public research for repair costs, specifications and resale comparisons. Only the question goes to search. Use Import for listing links. Research never changes workbook prices."
        )
        q = st.text_input(
            "Research question",
            max_chars=900,
            placeholder="What does Apple charge for iPhone 15 battery service in the US?",
        )
        if st.button("Search the web", disabled=not q.strip(), type="primary"):
            if re.search(r"facebook\.com|ebay\.com/itm|https?://", q, re.I):
                raise ai.Problem(
                    "Ask a general research question without listing links."
                )
            answer, links = ai.api(
                key(),
                ai.guard
                + "Research US iPhone resale or repair questions. Cite sources inline. Separate asking prices from completed sales. State dates and uncertainty. No marketplace listing lookups.",
                q,
                mode="live",
            )
            if not links:
                raise ai.Problem("No sources returned. Rephrase the question.")
            st.text(answer)
            for n, link in enumerate(links, 1):
                st.link_button(f"Source {n} · " + ai.urlsplit(link).hostname, link)


# Public search index only. No browser session, private API, page downloads or cookies.
import json

TOWNS = [
    "Wayne",
    "Totowa",
    "Pompton Lakes",
    "Little Falls",
    "Paterson",
    "Clifton",
    "Passaic",
    "Montclair",
    "Fair Lawn",
    "Paramus",
    "Hackensack",
    "Ridgewood",
    "Newark",
    "Parsippany",
    "Morristown",
    "Jersey City",
    "Hoboken",
    "West Orange",
    "Bloomfield",
    "Denville",
    "Oakland",
    "Mahwah",
    "West Milford",
    "Lincoln Park",
    "Butler",
    "Rockaway",
    "Livingston",
    "Fort Lee",
    "Garfield",
    "Nutley",
    "Wanaque",
    "Boonton",
    "Woodland Park",
    "Riverdale",
    "Pequannock",
]


def public_leads(term, area, include_uncertain=False):
    token = os.getenv("TAVILY_API_KEY", "").strip()
    if not token:
        raise ai.Problem(
            "Add TAVILY_API_KEY to Streamlit Secrets for public search. Gemini alone does not provide this connection."
        )
    result = ai.post_json(
        "Tavily",
        "https://api.tavily.com/search",
        {"Authorization": "Bearer " + token},
        dict(
            query=f"site:facebook.com/marketplace/item/ {term} for sale {area} NJ",
            search_depth="basic",
            include_domains=["facebook.com"],
            max_results=20,
            auto_parameters=False,
            include_answer=False,
            include_raw_content=False,
        ),
    )
    leads = {}
    for r in (result.get("results") or [])[:20]:
        if not isinstance(r, dict):
            continue
        try:
            source, url = ai.canonical(str(r.get("url", "")))
        except ai.Problem:
            continue
        if source != "Facebook" or url in leads:
            continue
        title = str(r.get("title") or "")[:320]
        text = title + " " + str(r.get("content") or "")[:950]
        if not re.search(r"\biphone\b|\biphone\d", text, re.I):
            continue
        if re.search(
            r"\b(sold|shipping only|out of stock|unavailable|case for|screen protector|wanted|looking to buy|box only|replica)\b",
            title,
            re.I,
        ):
            continue
        town = next(
            (
                x
                for x in TOWNS
                if re.search(
                    r"\b" + re.escape(x) + r"\s*,?\s+(?:NJ|New Jersey)\b", text, re.I
                )
            ),
            None,
        )
        if not town and not include_uncertain:
            continue
        k = e.identify(title) or e.identify(str(r.get("content", ""))[:550])
        if not k and not re.search(r"iphone\s*(1[1-7]|air)", text, re.I):
            continue
        amounts = set(re.findall(r"\$\s*([\d,]+(?:\.\d{1,2})?)", text))
        ask = None
        if len(amounts) == 1 and not re.search(
            r"down payment|/mo|per month", text, re.I
        ):
            try:
                ask = e.money(next(iter(amounts)).replace(",", "")) or None
            except ValueError:
                pass
        risk = e.risk(text)
        g = e.grade(text)
        if g == "Fair" and not re.search(r"\bfair\b|scratch|dent|wear", text, re.I):
            g = ai.unknown
        network = (
            "Locked"
            if re.search(r"\blocked\b|not unlocked", text, re.I)
            else "Unlocked" if re.search(r"\bunlocked\b", text, re.I) else ai.unknown
        )
        fields = dict.fromkeys(ai.details, ai.unknown)
        fields.update(
            phone=" · ".join(k) if k else ai.unknown,
            grade=g,
            ask=ask,
            shipping=None,
            network=network,
            town=town + ", NJ" if town else ai.unknown,
            ownership_warning=(
                "Warning"
                if risk == "Lock / ownership language"
                else "No explicit warning"
            ),
            concerns=risk or "Only a public search excerpt was available.",
            questions="Confirm town, pickup, price, capacity, condition, ownership and availability.",
        )
        model_hint = next(
            (m for m, p in e.patterns.items() if p.search(text.lower())), "iPhone"
        )
        leads[url] = dict(
            model_hint=model_hint + " · storage unverified",
            fields=fields,
            origin="Public search",
            updated=int(time.time()),
            pending=True,
            rev=uuid.uuid4().hex,
        )
    return leads


def store_leads(rows):
    ai.read_files()
    n = 0
    with db.connect() as sql:
        for url, rec in rows.items():
            n += sql(
                "INSERT INTO relay_files(url,payload,updated) VALUES(?,?,?) ON CONFLICT(url) DO NOTHING",
                (url, json.dumps(rec), rec["updated"]),
            ).rowcount
    return n


def quality(r):
    f = r["fields"]
    return (
        f["town"] != ai.unknown,
        f["phone"] != ai.unknown,
        f["ask"] is not None,
        f["grade"] != ai.unknown,
    )


def multi_search(term, areas, progress):
    from concurrent.futures import ThreadPoolExecutor, as_completed

    out, errors = {}, []
    done = 0
    # Bound concurrent requests and stop subsequent batches on quota or credential errors.
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i in range(0, len(areas), 3):
            jobs = {
                pool.submit(public_leads, term, town, True): town
                for town in areas[i : i + 3]
            }
            stop = False
            for job in as_completed(jobs):
                try:
                    for u, r in job.result().items():
                        if u not in out or quality(r) > quality(out[u]):
                            out[u] = r
                except ai.Problem as err:
                    errors.append(jobs[job] + " · " + str(err))
                    if re.search(
                        r"HTTP (?:400|401|403|429|432|433)|TAVILY_API_KEY", str(err)
                    ):
                        stop = True
                done += 1
                progress(done, len(areas))
            if stop:
                break
    return (
        dict(sorted(out.items(), key=lambda pair: quality(pair[1]), reverse=True)),
        errors,
        done,
    )


def label_for(u, r):
    f = r["fields"]
    price = "Ask unknown" if not f["ask"] else f"${f['ask']:,.2f}"
    name = (
        f["phone"]
        if f["phone"] != ai.unknown
        else r.get("model_hint", "iPhone · storage unknown")
    )
    return (
        f"{name}  ·  {price}  ·  "
        + (f["town"] if f["town"] != ai.unknown else "Location unverified")
        + "  ·  #"
        + u.split("/")[-1][-6:]
    )


def post_to_board(u, r):
    # Preserve prior edits and approvals. This is a board placement, never an assertion of verification.
    with db.connect() as sql:
        row = sql("SELECT payload FROM relay_files WHERE url=?", (u,)).fetchone()
        old = json.loads(row[0]) if row else {}
        if old.get("approved") or old.get("on_board"):
            return
        if old.get("fields"):
            r = old
        r = dict(r, on_board=True, pending=True)
        if row:
            sql(
                "UPDATE relay_files SET payload=?,updated=? WHERE url=? AND payload=?",
                (json.dumps(r), int(time.time()), u, row[0]),
            )
        else:
            sql(
                "INSERT INTO relay_files(url,payload,updated) VALUES(?,?,?) ON CONFLICT(url) DO NOTHING",
                (u, json.dumps(r), int(time.time())),
            )


def board_button(u, r, current, prefix):
    saved = current.get(u, {})
    if saved.get("approved"):
        st.caption("Already on Deal board · " + saved["approved"]["status"])
    elif saved.get("on_board"):
        st.success("Added to Deal board → Local review")
    elif st.button("Add to Deal board", key=prefix + u, type="primary"):
        post_to_board(u, r)
        st.rerun()


def board_review(records, c):
    selected = {
        u: r
        for u, r in records.items()
        if r.get("on_board") and not r.get("approved") and r.get("fields")
    }
    if not selected:
        return
    with st.expander(
        f"Local review · {len(selected)} awaiting verification", expanded=True
    ):
        st.caption(
            "Directly added from Local search. Confirm details before ranking. The town may be a mention only."
        )
        u = st.selectbox(
            "Local listing",
            list(selected),
            format_func=lambda u: label_for(u, selected[u]),
            key="local_board_pick",
        )
        if st.button("Move back to Review library", key="back" + u):
            update(u, dict(selected[u], on_board=False))
            st.rerun()
        review(u, selected[u], c)


def discover(current, c):
    st.subheader("Find nearby iPhones")
    st.caption(
        "Search public Facebook item links via Tavily. Location mentions are clues. Check pickup distance in the original listing."
    )
    a, b = st.columns(2)
    term = a.selectbox("Phone", ["iPhone", *e.models])
    all_towns = b.checkbox("All 35 towns", value=False)
    areas = (
        TOWNS if all_towns else st.multiselect("Search near", TOWNS, default=["Wayne"])
    )
    st.caption(
        f"Up to {len(areas)} basic Tavily credits per search · no Gemini calls. Results are combined by listing ID."
    )
    if st.button("Search Facebook listings", type="primary", disabled=not areas):
        if not os.getenv("TAVILY_API_KEY", "").strip():
            raise ai.Problem("Add TAVILY_API_KEY to Streamlit Secrets.")
        bar = st.progress(0)
        result = multi_search(
            term,
            areas,
            lambda n, total: bar.progress(
                n / total, text=f"{n} of {total} towns checked"
            ),
        )
        bar.empty()
        st.session_state.search_batch = (term, tuple(areas), result)
        st.session_state["public_page"] = 1
    if "search_batch" in st.session_state:
        t, a, (rows, errors, done) = st.session_state.search_batch
        st.caption(
            f"Last search · {t} · {done-len(errors)} of {len(a)} towns completed · {len(rows)} unique items"
        )
        if errors:
            st.warning(
                "Some searches failed. Successful matches are shown. " + errors[0]
            )
        nearby = {u: r for u, r in rows.items() if r["fields"]["town"] != ai.unknown}
        others = {u: r for u, r in rows.items() if r["fields"]["town"] == ai.unknown}
        if not rows:
            st.info(
                "No indexed iPhone item links found. Facebook may have more inside its own app."
            )
        else:
            include = st.checkbox(
                f"Include {len(others)} location-unverified matches (possibly outside NJ)",
                value=not nearby,
                key="include_location" + str(not nearby),
            )
            displayed = {**nearby, **others} if include else nearby
            st.caption(
                f"{len(nearby)} named NJ town matches · {len(others)} location unverified"
            )
            pages = max(1, (len(displayed) + 11) // 12)
            if st.session_state.get("public_page", 1) > pages:
                st.session_state["public_page"] = 1
            page = (
                st.number_input("Page", 1, pages, key="public_page") if pages > 1 else 1
            )
            for u, r in list(displayed.items())[(page - 1) * 12 : page * 12]:
                with st.container(border=True):
                    st.write(label_for(u, r))
                    left, right = st.columns(2)
                    with left:
                        st.link_button("Open on Facebook ↗", u)
                    with right:
                        board_button(u, r, current, "result")
                    if u not in current and st.button(
                        "Save draft only", key="draft" + u
                    ):
                        store_leads({u: r})
                        st.rerun()
            fresh = {u: r for u, r in displayed.items() if u not in current}
            if fresh and st.button(f"Save all {len(fresh)} new drafts to library"):
                store_leads(fresh)
                st.rerun()
    pending = {
        u: r
        for u, r in current.items()
        if r.get("origin") == "Public search" and r.get("pending")
    }
    if pending:
        st.subheader("Saved search drafts")
        choice = st.selectbox(
            "Select a phone",
            list(pending),
            format_func=lambda u: label_for(u, pending[u]),
        )
        board_button(choice, pending[choice], current, "saved")
        review(choice, pending[choice], c)


def scheduled_search():
    if not os.getenv("DATABASE_URL"):
        raise SystemExit("Set DATABASE_URL in Actions secrets.")
    from datetime import datetime, timezone

    index = int(time.time() // 14400)
    area = ["Wayne", "Paterson", "Clifton", "Montclair", "Paramus", "Parsippany"][
        index % 6
    ]
    results = public_leads("iPhone", area)
    print(
        "Search area",
        area,
        "eligible",
        len(results),
        "new drafts",
        store_leads(results),
    )


if __name__ == "__main__":
    try:
        scheduled_search()
    except ai.Problem as exc:
        raise SystemExit(str(exc))
    except Exception as exc:
        raise SystemExit(db.diagnosis(exc))
