"""Run against a clean demo deployment, never a real desk."""

import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        channel="chrome", args=["--disable-background-networking"]
    )
    t = browser.new_page()
    t.set_default_timeout(15000)
    t.goto(os.environ["DEMO_URL"], timeout=90000)
    errors = []
    t.on("pageerror", lambda e: errors.append(str(e)))
    t.fill("#pass", "demo")
    t.click("#login button")
    t.wait_for_selector(".row")
    print("queue", t.locator(".row").count(), flush=True)
    assert t.locator(".row").count() >= 5
    for f in ["brand", "state", "reason", "lang"]:
        v = t.locator("#" + f + " option").nth(1).get_attribute("value")
        t.select_option("#" + f, v)
        assert t.locator(".row").count() > 0
        if f == "brand":
            assert t.locator(".row").count() == 1
        t.select_option("#" + f, "")
    t.fill("#day", "2001-01-01")
    assert t.locator(".row").count() == 0
    t.fill("#day", "")
    t.fill("#search", "DEMO10000")
    assert t.locator(".row").count() == 1
    t.click(".row")
    t.wait_for_selector("#control")
    link = t.locator("a").get_attribute("href")
    c = browser.new_page(viewport={"width": 390, "height": 830})
    c.goto(os.environ["DEMO_URL"] + link)

    def send(text):
        c.fill("#message", text)
        c.click("button")
        c.wait_for_selector("text=" + text)

    send("Tomorrow morning")
    c.wait_for_selector("text=Confirm with Yes?")
    send("Tomorrow evening")
    c.wait_for_selector("text=evening — Confirm")
    send("Yes, correct")
    c.wait_for_selector("text=Demo only")
    t.wait_for_selector(".row .Resolved")
    assert t.locator(".stat b").nth(1).inner_text() == "1"
    assert t.locator(".stat b").nth(2).inner_text() == "20.0%"
    t.click("summary")
    assert "₹2.50" in t.inner_text("#cost")
    t.click("#tab")
    t.wait_for_selector(".log")
    assert "Confirmed by customer" in t.inner_text("#feed")
    assert c.evaluate("document.body.scrollWidth<=390")
    t.set_viewport_size({"width": 390, "height": 830})
    assert t.evaluate("document.body.scrollWidth<=390")
    assert not errors, errors
    print(
        "Verified search, filters, correction, timeline, KPIs, INR estimate, mobile widths"
    )
    browser.close()
