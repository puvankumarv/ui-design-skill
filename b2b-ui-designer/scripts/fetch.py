#!/usr/bin/env python3
"""Fetch a web page and its stylesheets for check_page (standard library only).

Only http and https. Each response is capped in size and time, redirects are followed, and requests
carry a generic User-Agent with nothing about the person running the check.
"""
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "Mozilla/5.0 (compatible; b2b-ui-designer-checker; +https://github.com/puvankumarv/ui-design-skill)"
MAX_PAGE = 3_000_000       # bytes
MAX_CSS = 1_500_000        # bytes per stylesheet
MAX_STYLESHEETS = 20
TIMEOUT = 20               # seconds per request
SKIP_CSS_HOSTS = ("fonts.googleapis.com", "use.typekit.net")  # font CSS varies by user agent and adds noise


CA_BUNDLES = ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt",
              "/usr/local/etc/openssl/cert.pem", "/opt/homebrew/etc/openssl@3/cert.pem")
CERT_HINT = ("Python can't find trusted CA certificates. On macOS with the python.org installer, run "
             "'Install Certificates.command' from your Python folder; or `pip install certifi`; "
             "or set SSL_CERT_FILE to a CA bundle.")


class FetchError(Exception):
    pass


def ssl_context():
    """A verifying TLS context. Some Pythons (notably the python.org macOS installer) ship with an empty
    certificate store, so fall back to certifi or the system's CA bundle. Verification is never disabled."""
    ctx = ssl.create_default_context()
    if ctx.cert_store_stats().get("x509_ca", 0) or os.environ.get("SSL_CERT_FILE"):
        return ctx
    candidates = []
    try:
        import certifi  # optional
        candidates.append(certifi.where())
    except ImportError:
        pass
    candidates += [c for c in CA_BUNDLES if os.path.isfile(c)]
    for cafile in candidates:
        try:
            ctx.load_verify_locations(cafile=cafile)
            return ctx
        except (OSError, ssl.SSLError):
            continue
    return ctx


def is_url(s):
    return bool(re.match(r"^https?://", str(s or ""), re.I))


def _decode(raw, content_type):
    m = re.search(r"charset=([\w-]+)", content_type or "", re.I) or \
        re.search(rb"<meta[^>]+charset=[\"']?([\w-]+)", raw[:4096], re.I)
    enc = m.group(1) if m else "utf-8"
    enc = enc.decode() if isinstance(enc, bytes) else enc
    try:
        return raw.decode(enc, errors="replace")
    except LookupError:
        return raw.decode("utf-8", errors="replace")


def get(url, max_bytes=MAX_PAGE, timeout=TIMEOUT):
    """GET url; returns (final_url, text, content_type). Raises FetchError with a readable reason."""
    if not is_url(url):
        raise FetchError(f"only http and https URLs can be fetched: {url!r}")
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,text/css;q=0.9,*/*;q=0.5",
        "Accept-Language": "en",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as resp:
            ctype = resp.headers.get("Content-Type", "")
            raw = resp.read(max_bytes + 1)
            final = resp.geturl()
    except urllib.error.HTTPError as e:
        raise FetchError(f"{url} answered HTTP {e.code} {e.reason}")
    except urllib.error.URLError as e:
        hint = f" {CERT_HINT}" if "CERTIFICATE_VERIFY_FAILED" in str(e.reason) else ""
        raise FetchError(f"couldn't reach {url}: {e.reason}.{hint}")
    except (TimeoutError, OSError, ValueError) as e:
        raise FetchError(f"couldn't fetch {url}: {e}")
    if len(raw) > max_bytes:
        raise FetchError(f"{url} is larger than {max_bytes // 1_000_000} MB")
    return final, _decode(raw, ctype), ctype


def page(url):
    """Fetch an HTML page. Returns (final_url, html)."""
    final, text, ctype = get(url)
    if ctype and not re.search(r"html|xml", ctype, re.I):
        raise FetchError(f"{final} is {ctype.split(';')[0]}, not an HTML page")
    return final, text


def stylesheet_fetcher(get_fn=None):
    """A function(url) -> css text that also follows one level of @import. get_fn is for tests."""
    get_fn = get_fn or (lambda u: get(u, max_bytes=MAX_CSS)[1])

    def fetch_css(url):
        css = get_fn(url)
        imports = re.findall(r"@import\s+(?:url\()?[\"']?([^\"')\s;]+)", css)
        for imp in imports[:5]:
            target = urllib.parse.urljoin(url, imp)
            if any(h in target for h in SKIP_CSS_HOSTS):
                continue
            try:
                css = get_fn(target) + "\n" + css
            except FetchError:
                pass
        return css
    return fetch_css
