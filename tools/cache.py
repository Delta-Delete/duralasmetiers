"""Actualise les URL des scripts et styles locaux sans modifier les données HTML."""
import argparse
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Liens locaux littéraux de pages statiques et imports conditionnels des iframes.
LINK = re.compile(r'''((?:href=|src=|import\()["'])(\.\.?/[\w./-]+\.(?:css|js))(?:\?v=[\w.-]+)?(?=["'])''')


def stamp(path, contents):
    def replace(match):
        asset = (path.parent / match[2]).resolve()
        if not asset.is_relative_to(ROOT):
            raise ValueError(f"{path.name} — chemin hors projet {match[2]}")
        data = contents[asset] if asset in contents else asset.read_bytes()
        version = hashlib.sha256(data).hexdigest()[:12]
        return f"{match[1]}{match[2]}?v={version}"

    # Garder notamment les fins de ligne propres à chaque page.
    return LINK.sub(replace, path.read_bytes().decode("utf-8")).encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="contrôler sans écrire")
    check = parser.parse_args().check
    contents = {}
    # Les deux imports doivent être versionnés avant leur script parent.
    pages = [ROOT / "embed-common.js", *sorted(ROOT.glob("embed*.html")), *sorted(ROOT.glob("*/*.html"))]
    for path in pages:
        contents[path] = stamp(path, contents)
    changed = [p for p, data in contents.items() if p.read_bytes() != data]
    if check and changed:
        raise SystemExit("Exécuter python3 tools/cache.py pour mettre à jour " +
                         ", ".join(str(p.relative_to(ROOT)) for p in changed))
    for path in changed:
        path.write_bytes(contents[path])
    print(f"Cache JS/CSS vérifié, {len(changed)} fichier(s) actualisé(s).")


if __name__ == "__main__":
    main()
