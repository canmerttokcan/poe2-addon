"""Collects the poe.ninja prices once for everybody. Runs hourly on GitHub; the addon reads the result from there.

Usage: python fetch.py <folder>   (the folder may hold the previous result)
"""
import datetime, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request

BASE = "https://poe.ninja/poe2/api/economy/"
EXCHANGE = ["Currency", "Fragments", "Abyss", "UncutGems", "LineageSupportGems", "Essences", "SoulCores", "Idols",
            "Runes", "Ritual", "Expedition", "Delirium", "Breach", "Verisium", "Forgemarks"]
STASH = ["UniqueWeapons", "UniqueArmours", "UniqueAccessories", "UniqueFlasks", "UniqueCharms", "UniqueJewels",
         "UniqueSanctumRelics", "UniqueTablets", "PrecursorTablets"]
PAUSE = 0.5  # seconds between two requests


def get(path, etag=None):
    """Returns (parsed body, etag); the body is None when nothing changed."""
    request = urllib.request.Request(BASE + path, headers={"User-Agent": "Poe2Addon-prices/1.0"})
    if etag:
        request.add_header("If-None-Match", etag)
    time.sleep(PAUSE)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response), response.headers.get("ETag")
    except urllib.error.HTTPError as error:
        if error.code == 304:
            return None, etag
        raise


def slug(league):
    return re.sub("[^a-z0-9]+", "-", league.lower()).strip("-")


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main(folder):
    folder.mkdir(parents=True, exist_ok=True)
    now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    leagues, _ = get("leagues")
    total = failed = 0
    for league in leagues:
        path = folder / (slug(league["id"]) + ".json")
        try:
            categories = json.loads(path.read_text(encoding="utf-8"))["categories"]
        except (OSError, ValueError, KeyError):
            categories = {}
        for kind, types in (("exchange/current/overview", EXCHANGE), ("stash/current/item/overview", STASH)):
            for name in types:
                total += 1
                old = categories.get(name, {})
                query = urllib.parse.urlencode({"league": league["id"], "type": name}, quote_via=urllib.parse.quote)
                try:
                    body, etag = get(f"{kind}?{query}", old.get("etag"))
                    categories[name] = {"checked": now(), "etag": etag, "body": body if body is not None else old["body"]}
                except (OSError, ValueError) as error:  # keep the previous prices of this category
                    failed += 1
                    print(f"{league['id']} / {name}: {error}", file=sys.stderr)
                    if failed > 10 and failed * 2 > total:
                        sys.exit("poe.ninja refuses most requests; stopping")
        write(path, {"updated": now(), "categories": categories})
    write(folder / "leagues.json", {"updated": now(), "leagues": leagues})
    print(f"{len(leagues)} leagues, {total} categories, {failed} failed")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))