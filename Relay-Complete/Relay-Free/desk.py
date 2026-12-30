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
    if rec.get("origin") == "Search index":
        st.warning(
            "Search results can be outdated. Check this exact listing before approving."
        )
    st.dataframe(
        [
            {"Field": name.replace("_", " ").title(), "AI extraction": fields[name]}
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
        ["Import", "Review library", "Find deals", "Web research"],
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
