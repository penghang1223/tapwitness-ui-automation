"""Optional offline Web smoke test. Run with a host Python that has Playwright and Chromium."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packs/playwright-python/tools"))
from tw_observation import watch_test_id


class WebSmoke(unittest.TestCase):
    def test_first_project(self):
        with tempfile.TemporaryDirectory() as folder:
            tool = Path(__file__).resolve().parents[1] / "tools/init_project.py"
            subprocess.run([sys.executable, "-B", str(tool), "--target", folder, "--pack",
                            "playwright-python"], check=True)
            fixture = Path(folder) / "index.html"
            fixture.write_text("<main>offline project smoke</main>", encoding="utf-8")
            result = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"],
                                    cwd=folder, env=dict(os.environ, TW_BASE_URL=fixture.as_uri()),
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("... ok", result.stderr)

    def test_terminal_and_window(self):
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get("TW_BROWSER_EXECUTABLE"))
            try:
                page = browser.new_page()
                for mode, final, ever in (("absent", False, False), ("flash", False, True),
                                          ("delayed", True, True), ("present", True, True)):
                    with self.subTest(mode=mode):
                        page.set_content("<main>local fixture</main>")
                        with watch_test_id(page, "error") as seen:
                            page.evaluate("""mode => {
                                const el = document.createElement('div');
                                el.dataset.testid = 'error';
                                if (mode === 'present') document.body.append(el);
                                if (mode === 'flash') { document.body.append(el); el.remove(); }
                                if (mode === 'delayed') setTimeout(() => document.body.append(el), 20);
                                window.done = false;
                                setTimeout(() => window.done = true, 50);
                            }""", mode)
                            page.wait_for_function("window.done === true")
                            self.assertEqual(page.get_by_test_id("error").count() > 0, final)
                            self.assertEqual(seen(), ever)
                        self.assertFalse(page.evaluate("Object.keys(window).some(k => k.startsWith('__tw_'))"))
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()
