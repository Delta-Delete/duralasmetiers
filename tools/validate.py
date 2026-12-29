"""Contrôles hors ligne des pages métiers. Exécuter avec python3 tools/validate.py."""
import json
import re
import unicodedata
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import TreeBuilder

ROOT = Path(__file__).resolve().parents[1]
# URL publiques à préserver et minimum de recettes, y compris les lignes de fusion.
CRAFTS = {"Armurier": 14, "Bricoleur": 19, "Enchanteur": 30, "Forgeron": 75,
          "Fusion": 20, "Poison": 11, "Remede": 11, "Sculpteur": 60}
HARVEST = {"Bucheron": "sureau cerisier sapin chene baobab",
           "Chasse": "sanglier aigle crocodile rhino wyverne",
           "Mineur": "fer cuivre argent or diamant"}
QUESTS = HARVEST.keys() | {"Armurier", "Bricoleur", "Forgeron", "Sculpteur"}
QUEST_IDS = "0 I II III IV V VI VII VIII IX X BONUS".split()

# Exceptions du dépôt d9d4be9. Seules ces occurrences sont non bloquantes.
KNOWN = Counter({
    ("liste_membres", "total affiché 804 au lieu de 806"): 1,
    ("MineurArtisans", "ligne tr implicite ou mal fermée"): 1,
    ("ChasseArtisans", "ligne tr implicite ou mal fermée"): 4,
    ("ArmurierArtisans", "@Mayar Dal Salan"): 1,
    ("ArmurierQuests", "@Mayar Dal Salan"): 1,
    ("ArmurierQuests", "@Urua- @Selsya Åsa"): 1,
    ("BricoleurQuests", "Holith"): 1,
    ("BucheronQuests", "@Jenaelynn"): 1,
    ("BucheronQuests", "@Fëanor- @Greil"): 1,
    ("BucheronQuests", "@Alienor"): 1,
    ("BucheronQuests", "@Ashaisha x1 (22/11/2025) -"): 1,
    ("ChasseQuests", "@Arkos Minhem"): 1,
    ("ChasseQuests", "@Gig'Gal Nam'kal x1 (05/06/26)"): 1,
    ("ChasseQuests", "@Urion Fordrannoir x1 (27/05/26)"): 1,
    ("MineurQuests", "@Zev (06/02/2026)"): 1,
})
issues = Counter()
stats = Counter()


class Page(HTMLParser):
    """Les fiches ferment explicitement leurs balises, sauf quelques lignes héritées."""
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.tree = TreeBuilder()
        self.stack = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()
        if self.stack:
            raise ValueError(f"balise <{self.stack[-1]}> non fermée")
        self.root = self.tree.close()

    def handle_starttag(self, tag, attrs):
        if tag == "tr" and self.stack[-1:] == ["tr"]:
            issues[self.path.stem, "ligne tr implicite ou mal fermée"] += 1
            self.handle_endtag("tr")
        if tag == "td" and self.stack[-1:] == ["table"]:
            issues[self.path.stem, "ligne tr implicite ou mal fermée"] += 1
            self.handle_starttag("tr", [])
        self.tree.start(tag, dict(attrs))
        self.stack.append(tag)
        if tag in "meta link base br hr img input source wbr".split():
            self.handle_endtag(tag)
            if tag == "br":
                self.tree.data("\n")

    def handle_endtag(self, tag):
        if tag == "tr" and self.stack[-1:] == ["table"]:
            issues[self.path.stem, "ligne tr implicite ou mal fermée"] += 1
            return
        if not self.stack or self.stack.pop() != tag:
            raise ValueError(f"balise </{tag}> inattendue ligne {self.getpos()[0]}")
        self.tree.end(tag)

    def handle_data(self, data):
        self.tree.data(data.replace("\n", " "))


def text(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def normalize(name):
    # Même règle que mentions-autolink.js, puis correspondance partielle unique.
    name = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", name))
    return " ".join(name.replace("’", "'").replace("‘", "'").lower().split())


def profiles(doc):
    names, urls = set(), set()
    for row in doc.findall(".//tbody/tr"):
        cells = row.findall("td")
        if len(cells) != 2 or len(cells[1].findall("a")) != 1:
            raise ValueError(f"ligne de profil incomplète {text(row)}")
        name, url = normalize(text(cells[0])), cells[1].find("a").get("href", "")
        if not name or name in names or url in urls or text(cells[1]) != url or not re.fullmatch(
                r"https://www\.lemondededuralas\.org/u[1-9]\d*", url):
            raise ValueError(f"profil invalide ou en double {text(row)}")
        names.add(name)
        urls.add(url)
    total = text(doc.find("body/p")).split(":")[-1].strip()
    if not names or total != str(len(names)):
        issues["liste_membres", f"total affiché {total} au lieu de {len(names)}"] += 1
    stats["profils"] = len(names)
    return names


def check_page(path, doc, names):
    scripts = {Path(urlsplit(s.get("src")).path).name for s in doc.findall(".//script[@src]")}
    if path.stem.endswith(("Artisans", "Quests")) and "mentions-autolink.js" not in scripts:
        raise ValueError("script des mentions absent")
    for node in doc.iter():
        if node.tag == "a" and not node.get("href"):
            raise ValueError(f"lien vide pour {text(node)}")
        for attr in ("href", "src"):
            if attr not in node.attrib:
                continue
            url = node.get(attr)
            link = urlsplit(url)
            if link.scheme or link.netloc:
                valid = link.scheme == "https" and link.hostname and not re.search(r"\s", url)
            else:
                target = (path.parent / unquote(link.path)).resolve()
                valid = ROOT in target.parents and target.is_file()
            if not valid:
                raise ValueError(f"lien ou fichier invalide {url!r}")
        if {"quest-members-list", "mentions-auto"}.intersection(node.get("class", "").split()):
            for part in re.split(r"\s+-\s+", text(node)):
                if not part or part == "...":
                    continue
                stats["mentions"] += part.count("@")
                name = normalize(re.sub(r"[.,;!?]$", "", part[1:]))
                if not part.startswith("@") or (name not in names and sum(
                        n.startswith((name + " ", name + "-")) for n in names) != 1):
                    issues[path.stem, part] += 1
                    stats["mentions non liées"] += part.count("@")

    sections = doc.findall('.//div[@class="quest-accordion"]/details')
    titles = [text(s.find("summary")) for s in sections]
    if len(set(titles)) != len(titles) or "" in titles:
        raise ValueError("rubrique sans titre ou en double")
    if path.stem.endswith("Quests"):
        if [title.split(".")[0] for title in titles] != QUEST_IDS:
            raise ValueError("numérotation ou ordre des quêtes incorrect")
        for title, section in zip(titles, sections):
            rows = section.findall(".//table//tr")
            fields = [text(r.find("th")) for r in rows]
            if fields not in (["Objectif", "Butin"], ["Conditions", "Objectif", "Butin"]) or any(
                    not text(r.find("td")) for r in rows):
                raise ValueError(f"objectif, butin ou conditions incomplets pour {title}")
        stats["quêtes"] += len(sections)
    if path.stem.endswith("Crafts"):
        check_recipes(path.parent.name, titles, sections)
    if path.stem.endswith("Ressources"):
        if "metiers-ressources.js" not in scripts:
            raise ValueError("script des ressources absent")
        check_resources(path.parent.name, doc)
    if path.stem.endswith("Artisans"):
        rows = [row for row in doc.findall(".//tr") if row.findall("td")]
        if not rows or any(len(row) != 3 or not all(map(text, row)) for row in rows):
            raise ValueError("tableau des artisans incomplet")


def check_resources(job, doc):
    data = json.loads(text(doc.find('.//script[@id="ressources-data"]')))
    keys = set()
    for row in data["resources"]:
        key = row["key"]
        if not key or key in keys or not row["label"] or len(row["values"]) != 5:
            raise ValueError(f"ressource incomplète ou en double ({key})")
        keys.add(key)
        for value in row["values"]:
            lines = value if isinstance(value, list) else [value]
            if not lines or not all(isinstance(s, str) and s.strip() for s in lines):
                raise ValueError(f"palier vide pour {key}")
    if not keys.issuperset(HARVEST[job].split()) or not keys.issuperset(data["aliases"].values()):
        raise ValueError("clé publique manquante ou alias sans cible")
    stats["ressources"] += len(keys)


def check_recipes(job, titles, sections):
    labels = set()
    width = 3 if job == "Fusion" else 1 if job in {"Poison", "Remede"} else 2
    for title, section in zip(titles, sections):
        rows = [r.findall("td") for r in section.findall(".//tr") if r.findall("td")]
        if not rows or (width == 2 and (len(rows) != 5 or len({text(r[0]) for r in rows}) != 5)):
            raise ValueError(f"paliers incomplets pour {title}")
        for cells in rows:
            if len(cells) != width or not all(map(text, cells)):
                raise ValueError(f"ligne incomplète pour {title}")
            if width == 3:
                if (title, text(cells[0])) in labels:
                    raise ValueError(f"fusion en double pour {title}")
                labels.add((title, text(cells[0])))
                continue
            cell = cells[-1]
            if text(cell) == "/":
                continue
            recipes = [s.strip() for s in "".join(cell.itertext()).splitlines() if s.strip()]
            names = [text(n) for n in cell.findall("strong")]
            if len(names) != len(recipes):
                raise ValueError(f"nom de recette ou séparation manquante pour {title}")
            for name, recipe in zip(names, recipes):
                label, _, costs = recipe.partition(":")
                if not name or name in labels or label.strip().rstrip("²") != name or any(
                        not c.strip() or re.match(r"^x?0\b", c.strip()) for c in costs.split("+")):
                    raise ValueError(f"recette incomplète ou en double pour {title} ({recipe})")
                labels.add(name)
    if len(labels) < CRAFTS[job]:
        raise ValueError(f"recettes manquantes ({len(labels)} sur {CRAFTS[job]})")
    stats["recettes et fusions"] += len(labels)


def main():
    directory = ROOT / "liste_membres.html"
    try:
        names = profiles(Page(directory).root)
    except (OSError, ValueError, AssertionError) as error:
        raise SystemExit(f"{directory.name} invalide ({error})") from error
    paths = {ROOT / j / f"{j}Artisans.html" for j in HARVEST.keys() | CRAFTS.keys()}
    paths.update(ROOT / j / f"{j}Quests.html" for j in QUESTS)
    paths.update(ROOT / j / f"{j[0]}Ressources.html" for j in HARVEST)
    for j in CRAFTS:
        prefix = j[0] if j in {"Enchanteur", "Poison", "Remede"} else j
        paths.add(ROOT / j / f"{prefix}Crafts.html")
    for path in sorted(paths):
        try:
            check_page(path, Page(path).root, names)
        except (OSError, ValueError, KeyError, TypeError, AssertionError) as error:
            issues[path.stem, str(error)] += 1
    print(f"{len(paths)} pages, " + ", ".join(f"{n} {name}" for name, n in stats.items()))
    for (page, message), count in issues.items():
        state = "AVERTISSEMENT connu" if count <= KNOWN[page, message] else "ERREUR"
        print(f"{state} • {page} ×{count} • {message}")
    return int(bool(issues - KNOWN))


if __name__ == "__main__":
    raise SystemExit(main())
