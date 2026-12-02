"""Static safety checks for the SAADA browser dashboard."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


class DashboardAssetTests(unittest.TestCase):
    def test_dashboard_assets_exist_and_are_nonempty(self):
        for name in ("index.html", "styles.css", "app.js", "README.md"):
            with self.subTest(name=name):
                self.assertTrue((WEB / name).is_file())
                self.assertGreater((WEB / name).stat().st_size, 0)

    def test_document_is_arabic_rtl_and_loads_local_assets(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        self.assertRegex(html, r'<html lang="ar" dir="rtl">')
        self.assertIn('href="styles.css"', html)
        self.assertIn('src="app.js"', html)
        self.assertNotRegex(html, r'<script[^>]+src="https?://')

    def test_console_is_allowlisted_and_does_not_use_shell_or_eval(self):
        js = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn('command === "clear"', js)
        self.assertIn('Object.hasOwn(responses, command)', js)
        self.assertNotRegex(js, r'\beval\s*\(|\bnew Function\s*\(|\blocalStorage\b|\bsessionStorage\b')
        self.assertNotRegex(js, r'fetch\s*\(\s*input')

    def test_assets_do_not_reference_remote_fonts_or_analytics(self):
        for name in ("index.html", "styles.css", "app.js"):
            content = (WEB / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                self.assertNotRegex(content, r'https?://(fonts\.googleapis\.com|www\.googletagmanager\.com|www\.google-analytics\.com)')


    def test_task_panel_uses_ephemeral_token_for_authenticated_api(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        js = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn('type="password"', html)
        self.assertIn('id="clear-token"', html)
        self.assertIn('id="task-create-form"', html)
        self.assertIn('apiCall("/v1/tasks", "GET")', js)
        self.assertIn('method, credentials: "same-origin"', js)
        self.assertIn('"Authorization": "Bearer " + sessionToken', js)
        self.assertIn('sessionToken = null', js)
        self.assertNotRegex(js, r'\\b(localStorage|sessionStorage|indexedDB)\\b')
        self.assertIn('apiCall("/v1/tasks", "POST", data)', js)
        self.assertIn('apiCall("/v1/tasks/" + encodeURIComponent(taskId) + "/transitions", "POST", { state: nextState })', js)


    def test_task_write_controls_use_only_supported_api_routes_and_states(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        js = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="task-create-form"', html)
        self.assertIn('name="task_id"', html)
        self.assertIn('name="priority"', html)
        self.assertIn('"/v1/tasks", "POST", data', js)
        self.assertIn('"/v1/tasks/" + encodeURIComponent(taskId) + "/transitions"', js)
        for state in ("pending", "in_progress", "blocked", "completed", "cancelled"):
            self.assertIn('"' + state + '"', js)
        self.assertIn('button.dataset.taskId = task.task_id', js)
        self.assertIn('button.dataset.nextState = nextState', js)
        self.assertIn('credentials: "same-origin"', js)
        self.assertNotRegex(js, r'\b(localStorage|sessionStorage|indexedDB)\b')

    def test_clear_token_aborts_pending_read_and_clears_rendered_task_data(self):
        js = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn("let taskRequestController = null", js)
        self.assertIn("taskRequestController.abort()", js)
        self.assertIn("taskResults.replaceChildren()", js)
        self.assertIn('count.textContent = "—"', js)
        self.assertIn("taskRequestController === controller", js)

    def test_overview_task_metric_is_bound_to_verified_task_fetch(self):
        html = (WEB / "index.html").read_text(encoding="utf-8")
        js = (WEB / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="metric-task-count"', html)
        self.assertIn('count.textContent = String(items.length)', js)
        self.assertIn('note.textContent = "آخر جلب موثّق من قاعدة المهام"', js)

if __name__ == "__main__":
    unittest.main()
