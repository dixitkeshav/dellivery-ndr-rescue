"""Test two browser contexts using fictional data."""

import os
from playwright.sync_api import sync_playwright

url = os.getenv("DEMO_URL", "http://127.0.0.1:8040").rstrip("/")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    desk = b.new_page()
    desk.goto(url + "/#/conversations", timeout=90000)
    desk.set_default_timeout(12000)
    desk.wait_for_selector("#feed")
    customer = b.new_page(viewport={"width": 390, "height": 844})
    customer.goto(desk.locator("a[href^='#/chat/']").evaluate("a=>a.href"))
    customer.wait_for_selector(".message")

    def toggle():
        desk.click("[data-act=toggle]")
        desk.click("[data-act=commit]")

    def send(page, msg):
        page.fill("#message", msg)
        page.click("#compose button")

    toggle()
    desk.wait_for_selector("#compose")
    send(customer, "Can you help me?")
    desk.wait_for_selector("#feed >> text=Can you help me?")
    send(desk, "Checking the delivery record")
    customer.wait_for_selector("text=Checking the delivery record", timeout=12000)
    toggle()
    desk.wait_for_selector("text=Take over")
    send(customer, "STOP")
    desk.wait_for_selector("text=Opted out")
    assert desk.locator("[data-act=toggle]").count() == 0
    print("Takeover, two-way messages, return to automation and STOP passed")
    b.close()
