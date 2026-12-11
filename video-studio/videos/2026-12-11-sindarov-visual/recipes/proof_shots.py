"""Phone-width screenshots of source pages: the page top (headline) and, when a phrase is given,
a view scrolled to that phrase with it highlighted in yellow. Usage: proof_shots.py <out_dir>"""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

TARGETS = [
    ("fide-worldcup", "https://www.fide.com/javokhir-sindarov-crowned-2025-fide-world-cup-champion/", "youngest"),
    ("fide-206", "https://www.fide.com/javokhir-sindarov-crowned-2025-fide-world-cup-champion/", "206 players"),
    ("chesscom-final", "https://www.chess.com/news/view/2025-fide-world-cup-final-tiebreaks", "youngest"),
    ("chesscom-g13", "https://www.chess.com/news/view/2026-fide-world-chess-championship-game-13", "46"),
    ("wiki-wcc", "https://en.wikipedia.org/wiki/World_Chess_Championship_2026", "undisputed"),
    ("wiki-candidates", "https://en.wikipedia.org/wiki/Candidates_Tournament_2026", "Sindarov"),
    ("wiki-wcc-players", "https://en.wikipedia.org/wiki/World_Chess_Championship_2026", "Defending champion"),
    ("aljazeera", "https://www.aljazeera.com/sports/2026/4/15/uzbek-chess-grandmaster-sindarov-sets-up-world-title-match-with-gukesh", None),
]

MARK_JS = """(phrase) => {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const el = n.parentElement;
    if (!el || el.closest('script,style,nav,header,footer')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 50 || getComputedStyle(el).visibility === 'hidden') continue;
    const i = n.data.indexOf(phrase);
    if (i < 0) continue;
    // highlight the whole sentence around the phrase
    const t = n.data;
    let a = t.lastIndexOf('.', i) + 1, b = t.indexOf('.', i + phrase.length);
    if (b < 0) b = t.length; else b += 1;
    while (t[a] === ' ') a++;
    const range = document.createRange();
    range.setStart(n, a); range.setEnd(n, b);
    const m = document.createElement('mark');
    m.style.cssText = 'background:#f5e400;color:#111;padding:0 2px;box-decoration-break:clone;-webkit-box-decoration-break:clone';
    range.surroundContents(m);
    m.scrollIntoView({block: 'center'});
    return m.textContent;
  }
  return null;
}"""

with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    ctx = b.new_context(viewport={"width": 432, "height": 768}, device_scale_factor=2.5,
                        is_mobile=True, has_touch=True, locale="en-US",
                        user_agent="Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36")
    only = set(sys.argv[2:])
    for name, url, phrase in TARGETS:
        if only and name not in only:
            continue
        page = ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(3500)
            title = page.title()
            body = page.inner_text("body")[:4000].lower()
            if "verify you are human" in body or "just a moment" in title.lower() or "access denied" in body:
                print(f"proof: {url} failed: bot check ({title!r}); dropped, not bypassed")
                continue
            # overlays are not the source: drop cookie, app-install and donation banners
            # (anything fixed or sticky, plus Wikipedia's central notice), then dismiss scroll locks
            page.evaluate("""() => {
              document.querySelectorAll('#siteNotice,#centralNotice,.frb,.cn-fundraising,[id*=onetrust],[class*=cookie],[id*=cookie]').forEach(e => e.remove());
              for (const e of document.querySelectorAll('body *')) {
                const p = getComputedStyle(e).position;
                if (p === 'fixed' || p === 'sticky') e.remove();
              }
              document.documentElement.style.overflow = 'auto'; document.body.style.overflow = 'auto';
            }""")
            page.wait_for_timeout(400)
            page.screenshot(path=str(OUT / f"{name}-top.png"))
            if phrase:
                got = page.evaluate(MARK_JS, phrase)
                if got:
                    page.wait_for_timeout(600)
                    page.screenshot(path=str(OUT / f"{name}-mark.png"))
                    print(f"proof: {name}: marked {got[:110]!r}")
                else:
                    print(f"proof: {name}: phrase {phrase!r} not found")
            print(f"proof: {name}: ok, title {title[:80]!r}")
        except Exception as e:
            print(f"proof: {url} failed: {type(e).__name__}: {str(e)[:160]}")
        finally:
            page.close()
    b.close()
