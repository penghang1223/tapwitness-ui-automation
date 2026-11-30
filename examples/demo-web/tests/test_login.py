"""Playwright 示例：验证登录成功、失败和退出。"""
import os
import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


class LoginFlowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.playwright = sync_playwright().start()
        executable = os.environ.get("TW_BROWSER_EXECUTABLE")
        options = {"headless": True}
        if executable:
            options["executable_path"] = executable
        try:
            cls.browser = cls.playwright.chromium.launch(**options)
        except Exception:
            cls.playwright.stop()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()

    def setUp(self):
        self.page = self.browser.new_page(viewport={"width": 1280, "height": 720})
        self.addCleanup(self.page.close)
        self.page.goto((Path(__file__).resolve().parents[1] / "index.html").as_uri())

    def login(self, password):
        self.page.get_by_label("账号").fill("demo")
        self.page.get_by_label("密码").fill(password)
        self.page.get_by_role("button", name="登录", exact=True).click()

    def test_login_and_logout(self):
        self.login("demo")
        expect(self.page.get_by_role("heading", name="任务列表")).to_be_visible()
        expect(self.page.get_by_role("listitem")).to_have_count(2)
        self.page.get_by_role("button", name="退出登录").click()
        expect(self.page.get_by_role("button", name="登录", exact=True)).to_be_visible()
        expect(self.page.get_by_role("heading", name="任务列表")).to_be_hidden()

    def test_invalid_password(self):
        self.login("wrong")
        expect(self.page.get_by_role("alert")).to_have_text("账号或密码错误")
        expect(self.page.get_by_role("heading", name="任务列表")).to_be_hidden()


if __name__ == "__main__":
    unittest.main()
