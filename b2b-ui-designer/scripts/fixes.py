#!/usr/bin/env python3
"""Fix suggestions for every check_page rule, and safe automatic fixes (standard library only).

Two parts:
  FIX / suggestion()  the concrete change to make for each rule: a snippet, a value or a rewrite.
  apply()             edits that can't change the design or the meaning of the page, applied to the
                      HTML text in place so formatting is preserved. Anything that needs judgement
                      (alt text, copy, colours, layout, proof) is left to a person and only suggested.

Used by check_page.py (--fix) and mcp_server.py (fix_page).
"""
import re
import struct
from pathlib import Path

# Rules apply() can fix on its own. Some only partly (noted in AUTO_NOTE).
AUTO = {"html-doctype", "html-lang", "html-charset", "html-viewport", "perf-lazy-below", "perf-lazy-hero",
        "perf-img-dimensions", "perf-fonts", "perf-blocking-script", "perf-video", "motion-autoplay",
        "css-100vh", "css-no-dark-scheme", "motion-reduced", "b2b-form-autocomplete"}
AUTO_NOTE = {
    "perf-img-dimensions": "only for local PNG, GIF, JPEG and WebP files it can read",
    "perf-fonts": "adds display=swap; reducing font families is up to you",
    "html-lang": "sets lang=\"en\"; change it if the page is in another language",
    "motion-autoplay": "adds muted and playsinline; a pause control is still up to you",
}

REDUCED_MOTION = ("@media (prefers-reduced-motion: reduce) {\n"
                  "  *, *::before, *::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important;"
                  " transition-duration: 0.01ms !important; scroll-behavior: auto !important; }\n}")

FIX = {
    # accessibility
    "a11y-contrast": "Darken the text (on light backgrounds) or lighten it (on dark ones) until it reaches the ratio; "
                     "tokens.py does this for every token pair: python3 scripts/tokens.py <direction> --report.",
    "a11y-focus": "Add a visible replacement: :focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; }",
    "a11y-img-alt": 'Describe what the image shows: <img alt="Close checklist with 3 tasks in review" ...>. '
                    'If it is decorative, use alt="".',
    "a11y-label": 'Pair a visible label with the field: <label for="email">Work email</label> '
                  '<input id="email" type="email" autocomplete="email">',
    "a11y-name": 'Give icon-only controls a name: <button aria-label="Close dialog">…</button>, or add visible text.',
    "a11y-target": "Set min-height: 44px (and min-width for icon buttons) on the control; never below 24px.",
    # semantic html
    "html-doctype": "Start the file with <!doctype html>.",
    "html-lang": 'Set the language: <html lang="en">.',
    "html-title": "Add <title>[Page] · [Product]</title> in <head>, naming the page first.",
    "html-viewport": '<meta name="viewport" content="width=device-width, initial-scale=1"> in <head>.',
    "html-charset": '<meta charset="utf-8"> as the first element in <head>.',
    "html-description": '<meta name="description" content="One sentence: what the product does and for whom.">',
    "html-main": "Wrap the page's main content (everything except nav and footer) in one <main id=\"main\">.",
    "html-h1": "Keep one <h1> for the page's main message and make section titles <h2>.",
    "html-heading-order": "Use the next level down (h2 → h3), styling the size with CSS instead of picking a smaller tag.",
    "html-clickable-div": "Use <a href> if it navigates, <button type=\"button\"> if it acts. Both get keyboard support free.",
    # performance
    "perf-img-dimensions": 'Add the image\'s real size: <img src="…" width="1200" height="750" alt="…"> (CSS can still resize it).',
    "perf-lazy-hero": 'Remove loading="lazy" from the hero image and add fetchpriority="high".',
    "perf-lazy-below": 'Add loading="lazy" decoding="async" to images below the first screen.',
    "perf-fonts": "Add &display=swap to the Google Fonts URL (or font-display: swap in @font-face); keep to 2 families plus a mono.",
    "perf-blocking-script": "Add defer: <script src=\"…\" defer></script>, or move third-party scripts to load after interaction.",
    "perf-video": "Add playsinline (and muted, preload=\"metadata\", poster) to the <video>.",
    # css
    "css-100vh": "Use 100dvh (dynamic) or 100svh (small) viewport units; on desktop they equal 100vh.",
    "css-no-dark-scheme": "Add color-scheme: light dark; to :root (or light/dark inside each theme block).",
    # motion
    "motion-reduced": "Add a reduced-motion block:\n" + REDUCED_MOTION,
    "motion-pause": "Pause on hover and keyboard focus, and add a visible control: "
                    ".marquee:hover, .marquee:focus-within { animation-play-state: paused; } "
                    "plus <button aria-pressed=\"false\">Pause</button> that toggles the animation.",
    "motion-autoplay": "Autoplaying video must be muted and have controls or a pause button: <video autoplay muted loop playsinline controls>.",
    "motion-long-hover": "Use 100–200ms for hover and press feedback: transition: background-color var(--dur-fast) var(--ease-out);",
    "motion-long": "Keep transitions under 800ms; reveals use var(--dur-reveal) (600ms).",
    "motion-properties": "Name the properties and animate only transform and opacity: transition: transform 200ms, opacity 200ms;",
    # b2b structure and conversion
    "b2b-sections": 'Mark each section with its blueprint id: <section data-section="hero">, "logos", "features", "proof", …',
    "b2b-primary-cta": 'Pick one conversion (see the blueprint for your sales motion), use the same label everywhere, '
                       'mark each instance data-cta="primary", and repeat it every 2–3 sections and in the final cta-band.',
    "b2b-hero-buttons": "Keep a primary and a ghost button; turn the rest into text links (\"See how it works →\").",
    "b2b-proof": "Add a proof section after the hero: customer logos, a case study with a metric, or a named quote. "
                 "Use [Customer logo] placeholders until the client supplies real ones.",
    "b2b-proof-before-ask": "Move the logo strip or a proof section above the first CTA below the hero.",
    "b2b-cta-band": "Keep one full-width CTA band (usually last before the footer); make earlier asks inline buttons.",
    "b2b-pricing-unit": 'Show the unit next to every price: "$30 per user / month, billed annually".',
    "b2b-pricing-enterprise": 'Add an Enterprise plan or a "Talk to sales" link for custom contracts.',
    "b2b-measure": "Cap reading width: p { max-width: 65ch; } (or var(--measure) from tokens.py).",
    "b2b-form-required": 'Mark optional fields in the label ("Phone (optional)") and keep required fields unmarked, or the reverse; say which.',
    "b2b-form-autocomplete": 'Add autocomplete="email" / "name" / "organization" / "tel" to personal fields.',
    "b2b-form-button": 'Name the outcome: "Book my demo", "Start free trial", "Create account", "Request a quote".',
    # ai slop
    "slop-gradient": "Replace the gradient with a neutral background (var(--bg) or var(--bg-subtle)) and one brand accent "
                     "on the primary button.",
    "slop-gradient-text": "Use solid text (color: var(--text)) and, at most, colour one key phrase with var(--accent-text).",
    "slop-default-color": "Choose a brand accent and generate tokens: python3 scripts/tokens.py <direction> --accent \"#yourhex\".",
    "slop-glass": "Use solid surfaces (background-color: var(--surface); border: 1px solid var(--border)); keep blur for one sticky nav at most.",
    "slop-emoji": "Remove the emoji, or use one consistent line-icon set (same stroke and size) with aria-hidden=\"true\".",
    "slop-buzzwords": "Replace each with what the product does, for whom, and the result.",
    "slop-unsourced-stat": 'Add the source: <p data-source="Customer survey, 2026">…</p> or a <cite>, or use "[Metric from client]".',
    "slop-fake-person": 'Use a real quote with full name, role and company, or "[Customer quote: name, role, company]".',
    "slop-vague-proof": 'Name customers ("Used by finance teams at [Customer], [Customer]") or remove the line.',
    "slop-lorem": "Write the real copy, or mark the gap clearly: \"[Headline: outcome for the buyer]\".",
    "slop-generic-heading": "State the benefit in the title.",
    "net-stylesheet": "Check the stylesheet URL loads publicly (no login, no blocking), or save the page with its CSS and check the file.",
    "net-js-rendered": "Check the rendered page instead: in a browser, save the DOM (DevTools → Elements → copy outerHTML) "
                       "to a file and run check_page on it, or check the built HTML your framework outputs.",
    "slop-placeholder-media": "Use a real product screenshot, customer or facility photo, or a labelled placeholder box describing the shot.",
}

BUZZ_HINTS = {
    "seamless": "say what connects to what (\"syncs with your ledger both ways\")",
    "seamlessly": "say what connects to what",
    "revolutionize": "name the change (\"close in 3 days instead of 10\")",
    "revolutionise": "name the change",
    "revolutionary": "name what is new",
    "supercharge": "say what gets faster and by how much",
    "turbocharge": "say what gets faster and by how much",
    "unlock": "say what the user can now do",
    "unleash": "say what the user can now do",
    "effortless": "say which steps disappear",
    "effortlessly": "say which steps disappear",
    "elevate": "say what improves",
    "empower": "say what the user can now do",
    "leverage": "use \"use\"",
    "cutting-edge": "name the capability",
    "game-changer": "name the result",
    "game-changing": "name the result",
    "next-generation": "say what it does that older tools don't",
    "next-gen": "say what it does that older tools don't",
    "world-class": "show proof instead",
    "best-in-class": "show proof instead",
    "robust": "name the guarantee (uptime, limits, recovery)",
    "synergy": "say what works together",
    "transformative": "name the change",
    "skyrocket": "give the real number with a source",
}

GENERIC_REWRITES = {
    "features": "\"Everything [audience] needs to [outcome]\"",
    "our features": "\"Everything [audience] needs to [outcome]\"",
    "key features": "\"Everything [audience] needs to [outcome]\"",
    "why choose us": "\"Why [audience] switch from [old way]\"",
    "why us": "\"Why [audience] switch from [old way]\"",
    "testimonials": "\"Teams that [achieved outcome]\"",
    "what our customers say": "\"Teams that [achieved outcome]\"",
    "what our clients say": "\"Teams that [achieved outcome]\"",
    "benefits": "\"What changes when [audience] use [product]\"",
    "our solutions": "\"[Product] for [industry / role]\"",
    "our services": "\"[Service] for [audience], from [start] to [finish]\"",
    "what we offer": "\"[What you get] for [audience]\"",
}


def suggestion(rule, **ctx):
    """The fix text for a finding; ctx carries details for rules with dynamic suggestions."""
    if rule == "slop-buzzwords" and ctx.get("words"):
        hints = [f"\"{w}\" → {BUZZ_HINTS[w]}" for w in ctx["words"] if w in BUZZ_HINTS]
        return FIX[rule] + (" " + "; ".join(hints) + "." if hints else "")
    if rule == "slop-generic-heading" and ctx.get("heading"):
        alt = GENERIC_REWRITES.get(ctx["heading"].lower())
        return FIX[rule] + (f" For example {alt}." if alt else "")
    if rule == "a11y-contrast" and ctx.get("fg_fix"):
        return (f"Change the text colour to {ctx['fg_fix']} (same hue, {ctx['ratio_fix']:.2f}:1), or the background "
                f"to {ctx['bg_fix']}.") if ctx.get("bg_fix") else f"Change it to {ctx['fg_fix']} (same hue, {ctx['ratio_fix']:.2f}:1)."
    return FIX.get(rule, "")


# ---------------------------------------------------------------- image sizes (for width/height)

def image_size(path):
    """(width, height) for a local PNG, GIF, JPEG or WebP file, or None."""
    try:
        data = Path(path).read_bytes()[:512 * 1024]
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR":
        return struct.unpack(">II", data[16:24])
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return struct.unpack("<HH", data[6:10])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X":
            w = 1 + int.from_bytes(data[24:27], "little")
            h = 1 + int.from_bytes(data[27:30], "little")
            return w, h
        if chunk == b"VP8L":
            b = data[21:25]
            w = 1 + (((b[1] & 0x3F) << 8) | b[0])
            h = 1 + (((b[3] & 0x0F) << 10) | (b[2] << 2) | ((b[1] & 0xC0) >> 6))
            return w, h
        if chunk == b"VP8 ":
            w, h = struct.unpack("<HH", data[26:30])
            return w & 0x3FFF, h & 0x3FFF
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    return None


# ---------------------------------------------------------------- automatic fixes

def _attr(tag, name):
    m = re.search(r"\s" + name + r"(?:\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+))?(?=[\s/>])", tag, re.I)
    if not m:
        return None
    v = m.group(1) or ""
    return v.strip("\"'")


def _add_attrs(tag, attrs):
    """Insert attrs (a string like ' loading="lazy"') before the tag's closing > or />."""
    m = re.search(r"\s*/?>$", tag)
    return tag[:m.start()] + attrs + tag[m.start():]


def _protected_spans(html):
    """Spans of comments, scripts and styles, which tag edits must skip."""
    return [m.span() for m in re.finditer(r"<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>", html, re.S | re.I)]


def _outside(pos, spans):
    return not any(a <= pos < b for a, b in spans)


def apply(html, base_dir=None, hero_img_srcs=None):
    """Apply safe fixes. Returns (new_html, changes) where changes is a list of {rule, change}.

    hero_img_srcs: srcs of images inside the hero (from check_page), which must not be lazy-loaded.
    Running it twice makes no further changes."""
    changes = []

    def note(rule, change):
        changes.append({"rule": rule, "change": change})

    hero = set(hero_img_srcs or [])
    # doctype
    if not re.match(r"\s*<!doctype", html, re.I):
        html = "<!doctype html>\n" + html.lstrip()
        note("html-doctype", "Added <!doctype html>.")
    # <html lang>
    m = re.search(r"<html\b[^>]*>", html, re.I)
    if m and _attr(m.group(0), "lang") in (None, ""):
        tag = re.sub(r"\slang(\s*=\s*(\"\"|''))?(?=[\s>])", "", m.group(0))
        html = html[:m.start()] + _add_attrs(tag, ' lang="en"') + html[m.end():]
        note("html-lang", 'Set <html lang="en">; change it if the page is in another language.')
    # charset + viewport in <head>
    head = re.search(r"<head\b[^>]*>", html, re.I)
    if head:
        inserts = []
        if not re.search(r"<meta\s[^>]*charset", html, re.I):
            inserts.append('<meta charset="utf-8">')
            note("html-charset", 'Added <meta charset="utf-8">.')
        if not re.search(r"<meta\s[^>]*name\s*=\s*[\"']?viewport", html, re.I):
            inserts.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
            note("html-viewport", "Added the viewport meta tag.")
        if inserts:
            html = html[:head.end()] + "\n" + "\n".join(inserts) + html[head.end():]

    # images: lazy-loading, hero priority, dimensions
    spans = _protected_spans(html)
    out, last, seen_first = [], 0, False
    lazy_added = sized = 0
    for m in re.finditer(r"<img\b[^>]*>", html, re.I):
        if not _outside(m.start(), spans):
            continue
        tag = m.group(0)
        src = _attr(tag, "src") or ""
        in_hero = src in hero or (not hero and not seen_first)
        seen_first = True
        new = tag
        loading = (_attr(new, "loading") or "").lower()
        if in_hero and loading == "lazy":
            new = re.sub(r"\sloading\s*=\s*([\"']?)lazy\1", "", new, flags=re.I)
            if _attr(new, "fetchpriority") is None:
                new = _add_attrs(new, ' fetchpriority="high"')
            note("perf-lazy-hero", f"Removed loading=\"lazy\" from hero image {src or '(no src)'} and set fetchpriority=\"high\".")
        elif not in_hero and _attr(new, "loading") is None:
            new = _add_attrs(new, ' loading="lazy"' + ("" if _attr(new, "decoding") else ' decoding="async"'))
            lazy_added += 1
        if (_attr(new, "width") is None or _attr(new, "height") is None) and base_dir and src \
                and not re.match(r"^[a-z]+:|^//", src, re.I):
            size = image_size(Path(base_dir) / src.split("?")[0])
            if size:
                w, h = size
                if _attr(new, "width") is None and _attr(new, "height") is None:
                    new = _add_attrs(new, f' width="{w}" height="{h}"')
                    sized += 1
        out.append(html[last:m.start()] + new)
        last = m.end()
    html = "".join(out) + html[last:]
    if lazy_added:
        note("perf-lazy-below", f'Added loading="lazy" decoding="async" to {lazy_added} below-the-fold image(s).')
    if sized:
        note("perf-img-dimensions", f"Added width and height to {sized} image(s) from the image files.")

    # videos: muted + playsinline on autoplay
    spans = _protected_spans(html)
    def fix_video(m):
        tag = m.group(0)
        if not _outside(m.start(), spans) or _attr(tag, "autoplay") is None:
            return tag
        add = ""
        if _attr(tag, "muted") is None:
            add += " muted"
        if _attr(tag, "playsinline") is None:
            add += " playsinline"
        if add:
            note("motion-autoplay" if "muted" in add else "perf-video", f"Added{add} to an autoplaying video.")
            return _add_attrs(tag, add)
        return tag
    html = re.sub(r"<video\b[^>]*>", fix_video, html, flags=re.I)

    # Google Fonts display=swap
    def fix_font(m):
        url = m.group(2)
        # Only stylesheet URLs (/css or /css2), never the bare origin used by <link rel="preconnect">.
        if re.search(r"fonts\.googleapis\.com/css2?\?", url) and "display=" not in url:
            note("perf-fonts", "Added display=swap to the Google Fonts link.")
            return m.group(1) + url + ("&" if "?" in url else "?") + "display=swap" + m.group(3)
        return m.group(0)
    html = re.sub(r"(href\s*=\s*[\"'])([^\"']+)([\"'])", fix_font, html, flags=re.I)

    # defer on blocking scripts in <head>
    hm = re.search(r"<head\b.*?</head>", html, re.S | re.I)
    if hm:
        block = hm.group(0)
        def fix_script(m):
            tag = m.group(0)
            if _attr(tag, "src") and _attr(tag, "defer") is None and _attr(tag, "async") is None \
                    and (_attr(tag, "type") or "").lower() != "module":
                note("perf-blocking-script", f"Added defer to {_attr(tag, 'src')}.")
                return _add_attrs(tag, " defer")
            return tag
        new_block = re.sub(r"<script\b[^>]*>", fix_script, block, flags=re.I)
        html = html[:hm.start()] + new_block + html[hm.end():]

    # autocomplete on personal fields
    spans = _protected_spans(html)
    auto = {"email": "email", "name": "name", "company": "organization", "organization": "organization", "phone": "tel", "tel": "tel"}
    def fix_input(m):
        tag = m.group(0)
        if not _outside(m.start(), spans) or _attr(tag, "autocomplete") is not None:
            return tag
        kind = (_attr(tag, "type") or "text").lower()
        name = (_attr(tag, "name") or "").lower()
        value = "email" if kind == "email" else "tel" if kind == "tel" else auto.get(name)
        if value:
            note("b2b-form-autocomplete", f'Added autocomplete="{value}" to the {name or kind} field.')
            return _add_attrs(tag, f' autocomplete="{value}"')
        return tag
    html = re.sub(r"<input\b[^>]*>", fix_input, html, flags=re.I)

    # CSS fixes inside <style> blocks
    styles = list(re.finditer(r"(<style\b[^>]*>)(.*?)(</style>)", html, re.S | re.I))
    if styles:
        all_css = "".join(s.group(2) for s in styles) + " ".join(re.findall(r'style="([^"]*)"', html))
        has_motion = bool(re.search(r"@keyframes|animation\s*:|transition\s*:", all_css))
        has_dark = bool(re.search(r"prefers-color-scheme\s*:\s*dark|data-theme\s*=\s*[\"']?dark", all_css))
        need_reduced = has_motion and "prefers-reduced-motion" not in all_css
        need_scheme = has_dark and "color-scheme" not in all_css and not re.search(r'<meta[^>]*name\s*=\s*["\']?color-scheme', html, re.I)
        out, last = [], 0
        for k, s in enumerate(styles):
            css = s.group(2)
            if re.search(r"(?<![\w.])100vh\b", css):
                css = re.sub(r"(?<![\w.])100vh\b", "100dvh", css)
                note("css-100vh", "Replaced 100vh with 100dvh.")
            if k == 0 and need_scheme:
                css = ":root { color-scheme: light dark; }\n" + css
                note("css-no-dark-scheme", "Added color-scheme: light dark to :root.")
            if k == len(styles) - 1 and need_reduced:
                css = css.rstrip() + "\n\n" + REDUCED_MOTION + "\n"
                note("motion-reduced", "Added a prefers-reduced-motion block that stops animations and transitions.")
            out.append(html[last:s.start()] + s.group(1) + css + s.group(3))
            last = s.end()
        html = "".join(out) + html[last:]
    return html, changes
