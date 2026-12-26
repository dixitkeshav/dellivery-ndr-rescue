"""Exercise only the isolated public demo with a fresh visitor."""

import os
from playwright.sync_api import sync_playwright

url = os.environ.get("DEMO_URL", "http://127.0.0.1:8040").rstrip("/")
with sync_playwright() as p:
    browser = p.chromium.launch(
        channel="chrome", args=["--disable-background-networking"]
    )
    t = browser.new_page(viewport={"width": 1440, "height": 960})
    t.set_default_timeout(7000)
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.goto(url, timeout=90000)
    t.wait_for_selector(".kpi", timeout=60000)
    assert t.locator(".kpi").count() == 6
    assert t.locator('a[aria-label="GitHub repository"]').count() == 1

    def click(key, value=None):
        t.click(
            '[data-act="'
            + key
            + '"]'
            + ("" if value is None else '[data-val="' + value + '"]')
        )

    def navigate(route, sel="h1"):
        t.evaluate('v=>location.hash="/"+v', route)
        t.wait_for_timeout(250)
        t.wait_for_selector(sel)

    assert t.locator(".kpi strong").all_inner_texts()[1] == "5"
    click("samples")
    t.wait_for_selector("text=Hide examples")
    click("period", "7D")
    assert t.locator(".plot button").count() == 7
    click("series", "Rate")
    click("date")
    t.click('dialog [data-val="90D"]')
    assert t.locator(".plot button").count() == 15
    click("alerts")
    t.keyboard.press("Escape")
    t.keyboard.press("Control+k")
    t.fill("#global", "DEMO10000")
    t.click('#results a[href="#/shipments/DEMO10000"]')
    t.wait_for_selector(".trace")
    navigate("shipments", "table")
    for width in (1100, 1152, 1280, 1366, 1440):
        t.set_viewport_size({"width": width, "height": 870})
        assert t.locator(".tablebox").evaluate("x=>x.scrollWidth<=x.clientWidth+1"), (
            width
        )
    click("next")
    click("prev")
    click("sort", "brand")
    click("columns")
    t.uncheck("[data-column=owner]")
    click("close")
    assert not t.locator('th:has-text("Owner")').count()
    click("filter")
    t.select_option("[name=brand]", label="Plum")
    t.click("#filters button")
    assert t.locator("tbody tr").count() > 0 and "Wakefit" not in t.inner_text("tbody")
    click("clear")
    t.fill("#filter", "DEMO10000")
    assert t.locator("tbody tr").count() == 1
    t.check("#bulk")
    with t.expect_download() as download:
        click("export")
    assert "DEMO10000" in download.value.path().read_text()
    t.click("tbody .icon")
    t.click('dialog a[href^="#/conversations/"]')
    t.wait_for_selector("#feed")
    c = browser.new_page(viewport={"width": 390, "height": 844})
    c.on("pageerror", lambda e: errors.append(str(e)))
    c.goto(t.locator("a[href^='#/chat/']").evaluate("a=>a.href"))
    c.set_default_timeout(7000)
    c.wait_for_selector(".message")

    def send(text):
        c.fill("#message", text)
        c.click("#compose button")
        c.wait_for_selector("text=" + text)

    send("Today morning")
    if c.locator("text=Confirm with Yes").count() == 0:
        send("Tomorrow morning")
    c.wait_for_selector("text=Confirm with Yes")
    send("Evening instead")
    c.wait_for_selector("text=evening — Confirm")
    assert c.locator("#calendar").count() == 0
    send("Yes, correct")
    c.wait_for_selector(".message:has-text('Demo only')")
    with c.expect_download() as download:
        c.click("#calendar")
    body = download.value.path().read_bytes()
    assert b"SUMMARY:Demo - Delivery retry - evening (IST)" in body
    assert b"DTSTART;VALUE=DATE:" in body and b"CLASS:PRIVATE" in body
    assert body.endswith(b"END:VCALENDAR\r\n") and b"DLV" not in body
    print("Mobile calendar after confirmation passed")
    t.wait_for_selector(".tag:has-text('Resolved')", timeout=12000)
    assert c.evaluate("document.body.scrollWidth<=390")
    print(
        "KPI, date range, chart, keyboard search, queue, CSV, correction and chat passed",
        flush=True,
    )
    for route in [
        "evidence",
        "overview",
        "shipments",
        "shipments/DEMO10000",
        "conversations",
        "agent-activity",
        "agent-activity/sample0",
        "analytics",
        "brands",
        "brands/Plum",
        "settings",
        "demo",
    ]:
        for width in [390, 1280]:
            t.set_viewport_size({"width": width, "height": 870})
            navigate(route)
            assert t.evaluate("document.body.scrollWidth<=innerWidth"), (
                route,
                width,
                t.evaluate("document.body.scrollWidth"),
            )
    for scenario in t.locator("#scenario option").all_text_contents():
        t.select_option("#scenario", label=scenario)
        for _ in range(3):
            if t.inner_text("[data-act=step]") == "Replay":
                break
            click("step")
        assert t.inner_text("[data-act=step]") == "Replay"
        click("reset")
    navigate("brands/Plum")
    t.select_option("[name=tone]", "Formal")
    t.click("#brandForm button")
    t.wait_for_selector("text=Server policy saved")
    t.reload()
    t.wait_for_selector("#preview")
    assert "Please confirm" in t.inner_text("#preview")
    navigate("settings")
    t.select_option("[name=theme]", "Light")
    t.uncheck("[name=history]")
    t.click("#settingsForm button")
    t.wait_for_selector("html.light")
    navigate("overview", ".kpi")
    assert t.locator(".kpi strong").all_inner_texts()[1:4] == ["5", "1", "20%"]
    navigate("analytics")
    assert "₹2.5" in t.inner_text("main")
    t.click("button[data-act=collapse]")
    click("profile")
    click("logout")
    t.wait_for_selector("#login")
    t.fill("#pass", "demo")
    t.click("#login button.primary")
    t.wait_for_selector(".kpi")
    assert not errors, errors
    print(
        "12 operator routes, mobile, demo scenarios, theme, settings and reauthentication passed"
    )
    browser.close()
