"""Contrôle du protocole Forumactif dans Chromium. Toutes les requêtes restent locales."""
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HOST = "https://forum.test/"
SITE = "https://metiers.test/"
SHELL = """<!doctype html><style>body{margin:0}iframe{display:block;width:100%;border:0}</style>
<iframe id="wrapper" style="height:460px"></iframe>
<script>
  window.heights = [];
  const frame = document.querySelector("iframe");
  window.onmessage = e => {
    if (e.origin !== 'https://metiers.test' || e.source !== frame.contentWindow ||
        e.data.type !== 'duralasmetiers:resize') return;
    heights.push(e.data.height);
    frame.style.height = Math.max(120, e.data.height) + 'px';
  };
  frame.onload = () => frame.contentWindow.postMessage({type:'duralasmetiers:requestResize'},
                                                      'https://metiers.test');
  frame.src = 'https://metiers.test/' + location.search.slice(1);
</script>"""


def test(browser, mode):
    page = browser.new_page(viewport={"width": 580, "height": 940})
    page.set_default_timeout(5000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname == "forum.test":
            return route.fulfill(content_type="text/html", body=SHELL)
        if url.hostname != "metiers.test":
            return route.abort()
        path = ROOT / url.path[1:]
        requests.append(path.name)
        if path.name == "version.json":
            return route.fulfill(json={"version": "test"},
                                 headers={"Last-Modified": "Mon, 01 Jan 2024 00:00:00 GMT"})
        if path.name == "embed-common.js":
            # Compter les mesures sans inclure d'instrumentation dans le code publié.
            code = path.read_text(encoding="utf-8")
            for name in ("getContentHeight", "getInnerHeight"):
                start = f"function {name}() {{"
                code = code.replace(start, start + " window.count = (window.count || 0) + 1;")
            return route.fulfill(body=code, content_type="text/javascript")
        if not path.is_file():
            errors.append(str(path))
            return route.abort()
        route.fulfill(path=path)

    page.route("**/*", serve)
    page.goto(HOST + "?embed" + mode + ".html?page=Forgeron/ForgeronQuests.html&max=900")
    table = page.frame_locator("#wrapper").frame_locator("#embed-frame")
    table.locator(".forum-mention").first.wait_for(state="attached")
    outer = page.main_frame.child_frames[0]
    inner = outer.child_frames[0]
    assert parse_qs(urlsplit(inner.url).query)["_embedv"] == ["test-1704067200000"]
    assert not {"embed-journal.js", "embed-portraits.js"} & set(requests)
    heights, counts = [], []
    for action in (None, "Tout ouvrir", "Tout fermer"):
        if action:
            table.get_by_role("button", name=action).click()
        # Laisser passer le dernier contrôle différé à 700 ms.
        page.wait_for_timeout(950)
        heights.append(page.locator("#wrapper").evaluate("el=>el.offsetHeight"))
        counts.append(outer.evaluate("()=>{const n=window.count||0;window.count=0;return n}"))
    assert not errors, errors
    assert heights[0] == heights[-1], heights
    if mode == "-scroll":
        assert heights == [460] * 3 and not page.evaluate("heights") and not any(counts)
    else:
        assert heights[0] < heights[1] and all(0 < n <= 24 for n in counts), (heights, counts)
        if mode == "-fitmax":
            assert heights[1] == 900
        else:
            assert heights[1] > 900
            page.locator("#wrapper").evaluate("el=>el.style.display='none'")
            inner.evaluate("document.querySelector('.toggle-all-details').click()")
            page.wait_for_timeout(800)
            assert page.evaluate("heights.at(-1)") == heights[0]
            page.locator("#wrapper").evaluate("el=>el.style.display='block'")
            page.wait_for_function("n=>heights.at(-1)===n", arg=heights[1])
    print(f"embed{mode} • hauteurs {heights} • mesures {counts}")
    page.close()


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("BROWSER_PATH"))
        for mode in ("", "-fitmax", "-scroll"):
            test(browser, mode)
        browser.close()
