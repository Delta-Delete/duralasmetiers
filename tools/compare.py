"""Comparer deux copies du site dans le même Chromium, sans contacter le forum."""
import argparse
import os
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[1]
# Variantes d'URL déjà utilisées sur le forum, y compris les alias historiques.
FILTERS = {
    "BRessources": "sureau cerisier sapin chene chêne baobab",
    "CRessources": "sanglier aigle crocodile rhino rhinoceros wyverne",
    "MRessources": "fer cuivre argent or diamant",
}


def local_page(browser, root, fonts):
    page = browser.new_page(viewport={"width": 580, "height": 940})
    page.set_default_timeout(6000)
    errors, requests = [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.hostname == "metiers.test":
            path = root / unquote(url.path.lstrip("/"))
            if path.is_file() and path.resolve().is_relative_to(root):
                requests.append(path.name)
                return route.fulfill(path=path)
            errors.append(f"Fichier absent {url.path}")
        # Sans les deux fichiers TTF facultatifs, tester la police de secours.
        if url.hostname == "fonts.googleapis.com":
            css = ""
            if fonts:
                for weight in (400, 700):
                    css += (f"@font-face{{font-family:Philosopher;font-weight:{weight};"
                            f"src:url(https://fonts.gstatic.com/philo-{weight}.ttf)}}")
            return route.fulfill(content_type="text/css", body=css)
        if fonts and url.hostname == "fonts.gstatic.com":
            return route.fulfill(path=fonts / Path(url.path).name,
                                 headers={"Access-Control-Allow-Origin": "*"})
        route.abort()

    page.route("**/*", serve)
    return page, errors, requests


def render(view, path, candidate):
    page, errors, requests = view
    requests.clear()
    page.goto(f"https://metiers.test/{path}")
    if "mentions-autolink.js" in requests:
        page.wait_for_function(
            "performance.getEntriesByType('resource').some(r => r.name.endsWith('/liste_membres.html'))")
    page.evaluate("document.fonts.ready")
    page.add_style_tag(content="body { background:#1a1817 }")
    snapshot = page.evaluate("""() => ({
      links: [...document.links].map(a => [a.textContent, a.href, a.target]),
      mentions: document.querySelectorAll('a.forum-mention').length,
      hasMembers: !!document.querySelector('.mentions-auto,.quest-members-list'),
      toggles: document.querySelectorAll('.toggle-all-details').length,
      tables: [...document.querySelectorAll('table')].map(t=>t.innerText),
    })""")
    count = requests.count("liste_membres.html")
    if candidate:
        assert count == int(snapshot["hasMembers"]), f"Requêtes d'annuaire sur {path} ({count})"
    assert not errors, (path, errors)
    return snapshot, count


def compare(browser, reference, fonts):
    old, new = (local_page(browser, root, fonts) for root in (reference, SITE))
    pages = sorted(p.relative_to(reference) for p in reference.glob("*/*.html"))
    assert pages and pages == sorted(p.relative_to(SITE) for p in SITE.glob("*/*.html"))
    captures = members = before = after = variants = 0
    for path in pages:
        keys = FILTERS.get(path.stem, "")
        for key in [""] + (keys.split() + ["inconnue"] if keys else []):
            url = str(path.as_posix()) + ("?res=" + key if key else "")
            base, old_count = render(old, url, False)
            current, new_count = render(new, url, True)
            assert base == current, f"Liens, boutons ou données différents sur {url}"
            if not key:
                members += current["mentions"]
                before += old_count
                after += new_count
            else:
                variants += 1
            for state in range(1 + current["toggles"]):
                if state:
                    for page, _, _ in (old, new):
                        page.locator(".toggle-all-details").evaluate("btn=>btn.click()")
                        assert not page.locator("details:not([open])").count(), url
                for width in (360, 580):
                    images = []
                    for page, _, _ in (old, new):
                        page.set_viewport_size({"width": width, "height": 940})
                        images.append(page.screenshot(full_page=True, animations="disabled"))
                    assert images[0] == images[1], f"Rendu différent sur {url} ({width}px, état {state})"
                    captures += 1
    print(f"{len(pages)} pages, {variants} filtres, {captures} paires de captures identiques.")
    print(f"{members} liens de profils conservés. Appels à l'annuaire par passage {before} → {after}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--fonts", type=Path, help="répertoire de philo-400.ttf et philo-700.ttf")
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("BROWSER_PATH"))
        compare(browser, args.reference.resolve(), args.fonts)
        browser.close()
