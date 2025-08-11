from playwright.sync_api import sync_playwright
import time

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)  # 不要 headless，會看到瀏覽器視窗
    page = browser.new_page()
    page.goto("https://example.com")
    time.sleep(10)  # 等待10秒，你可以看瀏覽器操作
    browser.close()