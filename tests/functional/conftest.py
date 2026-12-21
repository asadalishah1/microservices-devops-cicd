import os
import pathlib

import pytest
from selenium import webdriver

BASE_URL = os.getenv("BASE_URL", "http://localhost:5000")
REMOTE = os.getenv("SELENIUM_REMOTE_URL")
SCREENSHOTS = pathlib.Path(os.getenv("REPORT_DIR", "reports")) / "screenshots"


@pytest.fixture
def base_url():
    return BASE_URL


@pytest.fixture
def driver():
    options = webdriver.ChromeOptions()
    for arg in ("--headless=new", "--no-sandbox", "--disable-dev-shm-usage", "--window-size=1280,900"):
        options.add_argument(arg)
    if REMOTE:
        browser = webdriver.Remote(command_executor=REMOTE, options=options)
    else:
        browser = webdriver.Chrome(options=options)
    browser.implicitly_wait(3)
    yield browser
    browser.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Save a screenshot when a browser test fails."""
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed and "driver" in item.funcargs:
        SCREENSHOTS.mkdir(parents=True, exist_ok=True)
        name = "".join(c if c.isalnum() else "_" for c in item.name)
        item.funcargs["driver"].save_screenshot(str(SCREENSHOTS / f"{name}.png"))
