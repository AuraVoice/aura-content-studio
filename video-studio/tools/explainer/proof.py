"""Stage 2: proof screenshots, which double as the fact check.

For every source: a phone-width screenshot of the page top (headline). For every claim: the same page
scrolled to the claim's quote, the quote marked in yellow. A quote that is not on its page, a bot
check or an HTTP error stops the build with the line named; bot checks are never bypassed.
Writes assets/proof/<source>-top.png, assets/proof/<source>-L<line>C<claim>.png and assets/proof/proof.json.
Generalised from videos/2026-12-11-sindarov-visual/recipes/proof_shots.py.
"""
from __future__ import annotations

import difflib
import ipaddress
import re
import socket
from pathlib import Path
from urllib.parse import urlparse

from .common import StageError, load_episode, read_json, sha, timed, update_video, write_json

UA = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Mobile Safari/537.36")

CLEAN_JS = """() => {
  document.querySelectorAll('#siteNotice,#centralNotice,.frb,.cn-fundraising,[id*=onetrust],[class*=cookie],[id*=cookie]').forEach(e => e.remove());
  for (const e of document.querySelectorAll('body *')) {
    const p = getComputedStyle(e).position;
    if (p === 'fixed' || p === 'sticky') e.remove();
  }
  document.documentElement.style.overflow = 'auto'; document.body.style.overflow = 'auto';
}"""

# Finds the quote across text nodes (a quote may span a link or <em>), wraps each piece in a yellow
# <mark>, scrolls it to the middle and returns where it sits in the viewport (0..1), or null.
MARK_JS = """(quote) => {
  document.querySelectorAll('mark[data-proof]').forEach(m => m.replaceWith(...m.childNodes));
  document.body.normalize();
  const canon = (s) => s.replace(/[\\u2018\\u2019]/g, "'").replace(/[\\u201c\\u201d]/g, '"').replace(/[\\u2013\\u2014]/g, '-').toLowerCase();
  const nodes = [], walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const el = n.parentElement;
    if (!el || el.closest('script,style,noscript')) continue;
    nodes.push(n);
  }
  // one string of all text with whitespace collapsed, and a map back to (node, offset)
  let flat = '', map = [], prevSpace = true;
  for (const node of nodes) {
    const t = canon(node.data);
    for (let i = 0; i < t.length; i++) {
      const sp = /\\s/.test(t[i]);
      if (sp && prevSpace) continue;
      flat += sp ? ' ' : t[i]; map.push([node, i]); prevSpace = sp;
    }
  }
  const q = canon(quote).replace(/\\s+/g, ' ').trim();
  const at = flat.indexOf(q);
  if (at < 0) return null;
  const [n0, o0] = map[at], [n1, o1] = map[at + q.length - 1];
  const marks = [];
  for (let k = nodes.indexOf(n0); k <= nodes.indexOf(n1); k++) {
    const node = nodes[k];
    const a = node === n0 ? o0 : 0, b = node === n1 ? o1 + 1 : node.data.length;
    if (b <= a) continue;
    const r = document.createRange(); r.setStart(node, a); r.setEnd(node, b);
    const m = document.createElement('mark');
    m.dataset.proof = '1';
    m.style.cssText = 'background:#f5e400;color:#111;padding:0 2px;box-decoration-break:clone;-webkit-box-decoration-break:clone';
    r.surroundContents(m); marks.push(m);
  }
  if (!marks.length) return null;
  marks[0].scrollIntoView({block: 'center'});
  const top = marks[0].getBoundingClientRect().top, bot = marks[marks.length - 1].getBoundingClientRect().bottom;
  return {y: (top + bot) / 2 / innerHeight, text: marks.map(m => m.textContent).join('')};
}"""


def check_url(url: str) -> None:
    """Only public http(s) pages are sources. A file:// path, or a host that resolves to a loopback,
    private, link-local or reserved address, is refused before any page load: episode.json may be
    written by a run that read untrusted pages, and this stage would otherwise read local files."""
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise StageError(f"proof: source {url[:80]!r} refused: only public http(s) pages are sources")
    try:
        addrs = {a[4][0] for a in socket.getaddrinfo(parts.hostname, None)}
    except socket.gaierror as e:
        raise StageError(f"proof: source host {parts.hostname!r} does not resolve ({e})")
    for a in addrs:
        ip = ipaddress.ip_address(str(a).split("%")[0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise StageError(f"proof: source {url[:80]!r} refused: {parts.hostname} is a local or private address")


def closest(body: str, quote: str) -> str:
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", body) if 20 <= len(s.strip()) <= 400]
    best = max(sents, key=lambda s: difflib.SequenceMatcher(None, s.lower(), quote.lower()).ratio(), default="")
    return best[:160]


@timed
def run(vdir: Path):
    from playwright.sync_api import sync_playwright  # local: only this stage needs a browser

    ep = load_episode(vdir)
    out = vdir / "assets" / "proof"
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = out / "proof.json"
    manifest = read_json(manifest_path, default={"sources": {}, "claims": {}})
    by_source: dict[str, list[tuple[str, str]]] = {}
    for i, line in enumerate(ep["lines"], 1):
        for j, c in enumerate(line.get("claims", []), 1):
            by_source.setdefault(c["source"], []).append((f"L{i}C{j}", c["quote"]))
    urls = {s["id"]: s["url"] for s in ep["sources"]}

    todo = {sid: cl for sid, cl in by_source.items()
            if manifest["sources"].get(sid) != sha(urls[sid], cl)
            or not all((out / f"{sid}-{key}.png").exists() for key, _ in cl)}
    for sid in urls:  # sources no claim uses still get their top shot (a headline card)
        if sid not in by_source and not (out / f"{sid}-top.png").exists():
            todo.setdefault(sid, [])
    for sid in todo:  # every source is checked before the browser opens anything
        check_url(urls[sid])
    failures, shots = [], 0
    if todo:
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            ctx = browser.new_context(viewport={"width": 432, "height": 768}, device_scale_factor=2.5,
                                      is_mobile=True, has_touch=True, locale="en-US", user_agent=UA)
            for sid, claims in todo.items():
                url = urls[sid]
                page = ctx.new_page()
                try:
                    resp = None
                    for attempt in (1, 2):  # one retry on a load timeout
                        try:
                            resp = page.goto(url, wait_until="domcontentloaded", timeout=30000)
                            break
                        except Exception as e:  # noqa: BLE001 - Playwright raises its own TimeoutError
                            if attempt == 2 or "Timeout" not in type(e).__name__:
                                raise
                    page.wait_for_timeout(3500)
                    title = page.title()
                    body = page.inner_text("body")
                    low = body[:4000].lower()
                    reason = None
                    if resp is not None and resp.status >= 400:
                        reason = f"http_{resp.status}"
                    elif "verify you are human" in low or "just a moment" in title.lower() or "access denied" in low:
                        reason = "bot_check"
                    if reason:
                        for key, _ in claims:
                            manifest["claims"][f"{sid}-{key}"] = {"status": f"unsourced:{reason}"}
                            failures.append(f"{key} ({sid}): {reason} on {url}; never bypassed, use another source")
                        manifest["sources"].pop(sid, None)
                        continue
                    page.evaluate(CLEAN_JS)
                    page.wait_for_timeout(400)
                    page.screenshot(path=str(out / f"{sid}-top.png"))
                    shots += 1
                    ok = True
                    for key, quote in claims:
                        got = page.evaluate(MARK_JS, quote)
                        if not got:
                            ok = False
                            manifest["claims"][f"{sid}-{key}"] = {"status": "unsourced:not_found"}
                            failures.append(f"{key} ({sid}): quote {quote[:70]!r} not on the page; "
                                            f"closest: {closest(body, quote)!r}")
                            continue
                        page.wait_for_timeout(500)
                        page.screenshot(path=str(out / f"{sid}-{key}.png"))
                        shots += 1
                        manifest["claims"][f"{sid}-{key}"] = {"status": "sourced", "y": round(got["y"], 3)}
                    if ok:
                        manifest["sources"][sid] = sha(url, claims)
                except Exception as e:  # noqa: BLE001 - any page failure is reported per claim, kept with its type
                    for key, _ in claims:
                        manifest["claims"][f"{sid}-{key}"] = {"status": f"unsourced:{type(e).__name__}"}
                    failures.append(f"{sid}: {type(e).__name__}: {str(e)[:160]} ({url})")
                finally:
                    page.close()
            browser.close()
    write_json(manifest_path, manifest)
    statuses = [manifest["claims"].get(f"{c['source']}-L{i}C{j}", {}).get("status", "missing")
                for i, line in enumerate(ep["lines"], 1) for j, c in enumerate(line.get("claims", []), 1)]
    counts: dict[str, int] = {}
    for s in statuses:
        counts[s] = counts.get(s, 0) + 1
    dropped: dict[str, int] = {}
    for s in statuses:
        if s.startswith("unsourced:"):
            key = "dropped:" + s.split(":", 1)[1]
            dropped[key] = dropped.get(key, 0) + 1
    update_video(vdir, claims=counts, proof={"screenshots": shots, "cached": not todo, **dropped})
    if failures:
        raise StageError("proof: " + " | ".join(failures))
    return {"status": "ok" if todo else "cached", "screenshots": shots}
