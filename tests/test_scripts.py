import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class TestHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
        elif self.path == "/error":
            self.send_response(500)
        else:
            self.send_response(404)

        self.end_headers()

    def log_message(self, format, *args):
        pass


class TestHealthChecker(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), TestHandler
        )
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(
            target=cls.server.serve_forever,
            daemon=True
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def run_checker(self, url):
        return subprocess.run(
            [sys.executable, "scripts/health_checker.py", url],
            capture_output=True,
            text=True,
            timeout=10
        )

    def test_healthy_application(self):
        result = self.run_checker(self.url + "/health")
        self.assertEqual(result.returncode, 0)
        self.assertIn("UP", result.stdout)
        self.assertIn("200", result.stdout)

    def test_not_found(self):
        result = self.run_checker(self.url + "/missing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("DOWN", result.stdout)
        self.assertIn("404", result.stdout)

    def test_server_error(self):
        result = self.run_checker(self.url + "/error")
        self.assertEqual(result.returncode, 1)
        self.assertIn("DOWN", result.stdout)
        self.assertIn("500", result.stdout)

    def test_invalid_url(self):
        result = self.run_checker("invalid-url")
        self.assertEqual(result.returncode, 2)
        self.assertIn("URL must start", result.stderr)


class TestLogAnalyzer(unittest.TestCase):

    def run_analyzer(self, filename):
        return subprocess.run(
            [sys.executable, "scripts/log_analyzer.py", filename],
            capture_output=True,
            text=True,
            timeout=10
        )

    def test_log_summary(self):
        result = self.run_analyzer("tests/sample_access.txt")
        self.assertEqual(result.returncode, 0)
        self.assertRegex(result.stdout, r"Total Requests\s*:\s*12\b")
        self.assertRegex(result.stdout, r"404 Errors\s*:\s*2\b")
        self.assertRegex(result.stdout, r"Server Errors\s*:\s*2\b")
        self.assertRegex(result.stdout, r"Invalid Lines\s*:\s*1\b")

    def test_popular_pages(self):
        result = self.run_analyzer("tests/sample_access.txt")
        self.assertIn("/products: 4", result.stdout)

    def test_top_ip(self):
        result = self.run_analyzer("tests/sample_access.txt")
        self.assertIn("192.168.1.10: 5", result.stdout)

    def test_missing_file(self):
        result = self.run_analyzer("tests/nonexistent.log")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Error reading log file", result.stdout)


if __name__ == "__main__":
    unittest.main()
