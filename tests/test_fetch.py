"""URL checks against a local HTTP server, so CI never depends on the internet."""
import functools
import http.server
import io
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "b2b-ui-designer"
sys.path.insert(0, str(SKILL / "scripts"))
import check_page as cp  # noqa: E402
import fetch as net  # noqa: E402
import mcp_server as srv  # noqa: E402

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Remote</title>
<link rel="stylesheet" href="css/site.css">
<link rel="stylesheet" href="css/missing.css">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter&display=swap">
</head><body><main><h1>Remote page</h1><p class="muted">Muted text</p><p class="faint">Faint text</p></main></body></html>"""
SITE_CSS = '@import "extra.css";\n:root{--bg:#fff;--text:#111} body{color:var(--text);background-color:var(--bg)} p{max-width:65ch}\n.muted{color:#999;background-color:#fff}'
EXTRA_CSS = ".faint{color:#c8c8c8;background-color:#ffffff}"
JS_PAGE = '<!doctype html><html lang="en"><head><title>App</title></head><body><div id="root"></div><script src="/app.js"></script></body></html>'


class Handler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/old":
            self.send_response(301)
            self.send_header("Location", "/page.html")
            self.end_headers()
            return
        super().do_GET()

    def log_message(self, *args):
        pass


class LocalServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        (d / "css").mkdir()
        (d / "page.html").write_text(PAGE)
        (d / "css" / "site.css").write_text(SITE_CSS)
        (d / "css" / "extra.css").write_text(EXTRA_CSS)
        (d / "app.html").write_text(JS_PAGE)
        (d / "data.json").write_text("{}")
        (d / "big.html").write_text("<p>" + "x" * 5000 + "</p>")
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(d)))
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.dir.cleanup()

    def test_page_and_stylesheets(self):
        html, res = cp.check_url(self.base + "/page.html")
        self.assertIn("Remote page", html)
        where = {e["where"] for e in res["errors"] if e["rule"] == "a11y-contrast"}
        self.assertIn(".muted", where)       # from the linked stylesheet
        self.assertIn(".faint", where)       # from its @import
        self.assertEqual(res["stylesheets"]["fetched"], [self.base + "/css/site.css"])
        self.assertTrue(any("404" in f for f in res["stylesheets"]["failed"]))
        self.assertIn("net-stylesheet", {w["rule"] for w in res["warnings"]})
        self.assertNotIn("fonts.googleapis.com", " ".join(res["stylesheets"]["fetched"]))

    def test_redirect_is_followed(self):
        _, res = cp.check_url(self.base + "/old")
        self.assertEqual(res["url"], self.base + "/page.html")
        self.assertEqual(res["stylesheets"]["fetched"], [self.base + "/css/site.css"])

    def test_js_rendered_page_is_flagged(self):
        _, res = cp.check_url(self.base + "/app.html")
        self.assertIn("net-js-rendered", {w["rule"] for w in res["warnings"]})

    def test_refusals(self):
        with self.assertRaises(net.FetchError):
            net.page(self.base + "/data.json")       # not HTML
        with self.assertRaises(net.FetchError):
            net.page(self.base + "/nope.html")       # 404
        with self.assertRaises(net.FetchError):
            net.page("file:///etc/hosts")            # scheme
        with self.assertRaises(net.FetchError):
            net.get(self.base + "/big.html", max_bytes=1000)

    def test_cli(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = cp.main([self.base + "/page.html"])
        self.assertEqual(code, 1)
        self.assertIn(f"Checked {self.base}/page.html with 1 stylesheet(s), 1 unreachable", out.getvalue())
        with redirect_stdout(io.StringIO()):
            self.assertEqual(cp.main([self.base + "/page.html", "--fix"]), 2)   # needs --out
        with tempfile.TemporaryDirectory() as d, redirect_stdout(io.StringIO()):
            dest = Path(d) / "fixed.html"
            cp.main([self.base + "/page.html", "--fix", "--out", str(dest)])
            # this page only lacks things --fix can't do, so nothing is written unless there were changes
            self.assertFalse(dest.exists())

    def test_mcp_url(self):
        def call(args):
            return srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                               "params": {"name": "check_page", "arguments": args}})["result"]
        r = call({"url": self.base + "/page.html"})
        self.assertFalse(r["isError"])
        self.assertEqual(r["structuredContent"]["url"], self.base + "/page.html")
        self.assertTrue(call({})["isError"])
        self.assertTrue(call({"url": self.base + "/page.html", "html": "<p>x</p>"})["isError"])
        self.assertTrue(call({"url": self.base + "/nope.html"})["isError"])

    def test_local_files_still_work(self):
        res = cp.check(PAGE)
        self.assertNotIn("url", res)
        self.assertNotIn("net-stylesheet", {w["rule"] for w in res["warnings"]})


class Offline(unittest.TestCase):
    def test_injected_fetcher(self):
        css = {"https://x.test/a.css": "@import url('b.css');", "https://x.test/b.css": ".m{color:#aaa;background-color:#fff}"}
        def get(u):
            if u not in css:
                raise net.FetchError(f"{u} answered HTTP 404 Not Found")
            return css[u]
        html = PAGE.replace("css/site.css", "a.css")
        res = cp.check(html, base_url="https://x.test/page", fetch_css=net.stylesheet_fetcher(get))
        self.assertIn(".m", {e["where"] for e in res["errors"] if e["rule"] == "a11y-contrast"})

    def test_base_href(self):
        seen = []
        def get(u):
            seen.append(u)
            return ""
        html = PAGE.replace("<head>", '<head><base href="https://cdn.test/assets/">')
        cp.check(html, base_url="https://x.test/page", fetch_css=net.stylesheet_fetcher(get))
        self.assertIn("https://cdn.test/assets/css/site.css", seen)


if __name__ == "__main__":
    unittest.main()
