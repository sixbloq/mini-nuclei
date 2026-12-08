import contextlib
import io
import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from mininuclei.cli import main
from mininuclei.engine import ScanOptions, scan
from mininuclei.templates import load_templates

TEMPLATES = Path(__file__).parent.parent / "mininuclei" / "templates"


class TestHandler(BaseHTTPRequestHandler):
    routes = {
        "/": (200, {"Content-Type": "text/html"}, b"<html>hola</html>"),
        "/.env": (200, {"Content-Type": "text/plain"}, b"APP_KEY=secret\nDB_PASSWORD=x\n"),
        "/.git/config": (200, {"Content-Type": "text/plain"}, b"[core]\n\trepositoryformatversion = 0\n"),
        "/robots.txt": (200, {"Content-Type": "text/plain"}, b"User-agent: *\nDisallow: /admin\n"),
    }

    def do_GET(self):
        status, headers, body = self.routes.get(
            self.path, (404, {"Content-Type": "text/plain"}, b"not found")
        )
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        body = b"ok"
        self.send_response(200)
        self.send_header("Allow", "GET, POST, OPTIONS, TRACE")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), TestHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_main(self, argv):
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(buffer):
            code = main(argv)
        return code, buffer.getvalue()

    def test_scan_finds_exposed_files_and_headers(self):
        wanted = {"exposed-env", "exposed-git", "security-headers", "http-methods"}
        templates = [
            template for template in load_templates([TEMPLATES]) if template.id in wanted
        ]
        matches = scan([self.url], templates, ScanOptions(concurrency=2, timeout=5))
        ids = {match.template_id for match in matches}
        self.assertEqual(ids, wanted)
        env_match = next(match for match in matches if match.template_id == "exposed-env")
        self.assertTrue(env_match.url.endswith("/.env"))
        # security-headers has several requests but only one match per URL.
        headers_matches = [m for m in matches if m.template_id == "security-headers"]
        self.assertEqual(len(headers_matches), 1)

    def test_scan_no_findings_for_missing_paths(self):
        templates = [
            template
            for template in load_templates([TEMPLATES])
            if template.id == "exposed-env"
        ]
        matches = scan([self.url + "/nada"], templates, ScanOptions(concurrency=2, timeout=5))
        self.assertEqual(matches, [])

    def test_cli_json_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            json_path = Path(tmp) / "report.json"
            code, output = self.run_main(
                ["-u", self.url, "--json", str(json_path), "-s", "high"]
            )
            self.assertEqual(code, 1)
            self.assertIn("exposed-env", output)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            ids = {match["template_id"] for match in payload["matches"]}
            self.assertIn("exposed-env", ids)
            self.assertNotIn("security-headers", ids)

    def test_cli_no_findings_exit_zero(self):
        code, output = self.run_main(["-u", self.url + "/nada", "-s", "high"])
        self.assertEqual(code, 0)
        self.assertIn("Sin hallazgos", output)

    def test_cli_list_templates(self):
        code, output = self.run_main(["--list-templates"])
        self.assertEqual(code, 0)
        self.assertIn("exposed-env", output)


if __name__ == "__main__":
    unittest.main()
