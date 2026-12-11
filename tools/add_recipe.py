#!/usr/bin/env python3
"""Import a recipe from a web page into data/recipes/.

Usage: add_recipe.py <url> [category] [data_dir]
Reads the schema.org Recipe JSON-LD that most recipe sites publish.
Exits non-zero (with a message) if no usable recipe is found.
"""
import html, io, json, os, re, sys, urllib.request

# Browser-like headers: some sites reject obvious scripts
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 "
      "(KHTML, like Gecko) Version/17.0 Safari/605.1.15")


def fetch(url, binary=False):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if binary else data.decode(r.headers.get_content_charset() or "utf-8", "replace")


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", str(s)))
    return re.sub(r"\s+", " ", s.replace("\xa0", " ")).strip()


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:80] or "recipe"


def find_recipe(node):
    if isinstance(node, list):
        for n in node:
            r = find_recipe(n)
            if r:
                return r
    elif isinstance(node, dict):
        t = node.get("@type")
        if t == "Recipe" or (isinstance(t, list) and "Recipe" in t):
            return node
        for k in ("@graph", "mainEntity", "mainEntityOfPage"):
            if k in node:
                r = find_recipe(node[k])
                if r:
                    return r
    return None


def get_recipe(page):
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(html.unescape(m.group(1).strip()) if m.group(1).strip().startswith("&") else m.group(1).strip())
        except ValueError:
            continue
        r = find_recipe(data)
        if r:
            return r
    return None


def page_lines(page):
    """Visible text of a page as a list of lines."""
    t = re.sub(r"(?is)<(script|style|noscript|svg|nav|header|footer|form|head)[^>]*>.*?</\1>", " ", page)
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|ul|ol|h[1-6]|tr|section|article)>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    out = []
    for ln in t.split("\n"):
        ln = re.sub(r"\s+", " ", ln.replace("\xa0", " ")).strip()
        if ln:
            out.append(ln)
    return out


ING_H = re.compile(r"^ingredients?\b[\s:]*$", re.I)
STEP_H = re.compile(r"^(instructions?|directions?|method|preparation|steps?|how to make( it)?)\b[\s:]*$", re.I)
END_H = re.compile(r"^(notes?|tips?|nutrition|nutritional|print|share|pin|did you make|you (may|might) also|related|leave a|comments?|more recipes|recipe notes|storage|enjoy)\b", re.I)


def html_recipe(page, url):
    """Best effort: read Ingredients/Directions sections out of plain post text."""
    lines = page_lines(page)
    found = _by_headings(page, lines) or _by_quantities(page, lines)
    return found


def _meta(page, lines):
    m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', page, re.I) \
        or re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S | re.I) or re.search(r"<title>(.*?)</title>", page, re.S | re.I)
    title = clean(m.group(1)) if m else "Recipe"
    title = re.split(r"\s+[|–—»-]\s+", title)[0]
    im = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page, re.I)
    return title, (im.group(1) if im else None)


QTY = re.compile(r"^(\d|[½¼¾⅓⅔⅛]|an? |one |two |three |pinch|dash|zest|juice)", re.I)


def _by_quantities(page, lines):
    """No headings: a run of quantity-led lines is the ingredients; long sentence lines after it are the steps."""
    for i in range(len(lines) - 3):
        if not all(QTY.match(lines[i + k]) and len(lines[i + k]) < 140 for k in range(3)):
            continue
        j = i
        while j < len(lines) and not (len(lines[j]) >= 70 and not QTY.match(lines[j])):
            if len(lines[j]) > 140:
                break
            j += 1
        ings = lines[i:j]
        steps = []
        for x in lines[j:j + 40]:
            if len(x) < 40 or END_H.match(x):
                break
            steps.append(x)
        if len(ings) >= 3 and steps:
            title, img = _meta(page, lines)
            return {"name": title, "recipeIngredient": ings, "recipeInstructions": steps,
                    "recipeYield": "", "image": img}
    return None


def _by_headings(page, lines):
    for i, ln in enumerate(lines):
        if not ING_H.match(ln):
            continue
        j = next((k for k in range(i + 1, min(i + 60, len(lines))) if STEP_H.match(lines[k])), None)
        if j is None:
            continue
        ings = lines[i + 1:j]
        steps = []
        for x in lines[j + 1:j + 60]:
            if END_H.match(x):
                break
            steps.append(x)
        if len(ings) >= 2 and steps:
            title, img = _meta(page, lines)
            yl = next((x for x in lines[max(0, i - 8):i] if re.match(r"(yield|serves?|makes|servings)\b", x, re.I)), "")
            return {"name": title, "recipeIngredient": ings, "recipeInstructions": steps,
                    "recipeYield": re.sub(r"^(yield|serves?|makes|servings)\b[:\s]*", "", yl, flags=re.I),
                    "image": img}
    return None


def steps_of(instr):
    out = []
    if isinstance(instr, str):
        for line in re.split(r"\n+", instr):
            if clean(line):
                out.append({"text": clean(line)})
    elif isinstance(instr, list):
        for x in instr:
            if isinstance(x, str):
                out += steps_of(x)
            elif isinstance(x, dict):
                if x.get("@type") == "HowToSection" or "itemListElement" in x:
                    if x.get("name"):
                        out.append({"group": clean(x["name"])})
                    out += steps_of(x.get("itemListElement", []))
                elif x.get("text") or x.get("name"):
                    out.append({"text": clean(x.get("text") or x.get("name"))})
    elif isinstance(instr, dict):
        out += steps_of([instr])
    return out


def image_url(img):
    if isinstance(img, str):
        return img
    if isinstance(img, list) and img:
        return image_url(img[0])
    if isinstance(img, dict):
        return img.get("url") or img.get("contentUrl")
    return None


def main(url, category, data, recipe_json=""):
    rd = os.path.join(data, "recipes")
    os.makedirs(rd, exist_ok=True)
    os.makedirs(os.path.join(data, "photos"), exist_ok=True)
    pre = {}
    if recipe_json.strip():
        pre = json.loads(recipe_json)
        if not url:                          # phone sends the page address inside the data
            url = str(pre.get("pageUrl") or "").strip()
    if os.environ.get("NEW_CATEGORY", "").strip():
        category = os.environ["NEW_CATEGORY"].strip()
    if category.strip() in ("", "+ New category..."):
        category = "New"                     # fallback if no real name was chosen
    for fn in os.listdir(rd):
        if url and fn.endswith(".json") and json.load(open(os.path.join(rd, fn))).get("source") == url:
            print(f"Already added: {fn}")
            return 0
    page_text = ""
    r = find_recipe(pre) if recipe_json.strip() else None   # data supplied by the phone
    if not r and url:                                       # otherwise fetch the page ourselves
        page_text = fetch(url)
        r = get_recipe(page_text) or html_recipe(page_text, url)
        if r and not r.get("@type"):
            print("note: read recipe from the page text (no structured data)")
    if not r and page_text:
        try:
            import collections
            blocks = re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', page_text, re.S | re.I)
            types = []
            for b in blocks:
                try:
                    d = json.loads(b.strip())
                except ValueError as ex:
                    types.append("INVALID_JSON(" + str(ex)[:40] + ")"); continue
                def ty(n):
                    if isinstance(n, list): return [ty(x) for x in n]
                    if isinstance(n, dict): return [n.get("@type")] + ([ty(n["@graph"])] if "@graph" in n else [])
                    return None
                types.append(ty(d))
            cls = sorted({c for m in re.findall(r'class=["\']([^"\']+)["\']', page_text) for c in m.split()
                          if re.search(r'ingredient|instruction|direction|recipe|method|step', c, re.I)})
            L = page_lines(page_text)
            k = next((n for n, x in enumerate(L) if re.match(r"\d+(\s|/)?.*\b(cups?|tbsp|tsp|tablespoons?|teaspoons?)\b", x, re.I)), 0)
            print("::notice title=Lines::" + " ¦ ".join(f"{n}:{x[:90]}" for n, x in enumerate(L[max(0,k-6):k+50], max(0,k-6))))
            print(f"::notice title=Page classes::{cls[:60]}")
            i = page_text.lower().find("ingredients")
            print(f"::notice title=Page snippet::{clean(page_text[max(0,i-200):i+600])[:500]}")
            print(f"::notice title=Page diagnostics::len={len(page_text)} ldjson_blocks={len(blocks)} types={json.dumps(types)[:400]} has_Recipe_word={'Recipe' in page_text} wprm={'wprm' in page_text.lower()}")
        except Exception as ex:
            print(f"::notice title=Page diagnostics::failed {ex}")
    if not r:
        print("::error::no recipe data found on that page (site may be paywalled or blocking bots)")
        return 2
    title = clean(r.get("name", ""))
    ings = [{"group": clean(i).rstrip(":")} if clean(i).endswith(":") and not re.search(r"\d", clean(i)) else {"text": clean(i)}
            for i in (r.get("recipeIngredient") or r.get("ingredients") or []) if clean(i)]
    steps = steps_of(r.get("recipeInstructions"))
    if not title or not ings or not steps:
        print("::error::recipe data incomplete (title/ingredients/steps missing)")
        return 2
    y = r.get("recipeYield")
    if isinstance(y, list):
        y = y[0] if y else ""
    slug, n = slugify(title), 2
    base = slug
    while os.path.exists(os.path.join(rd, slug + ".json")):
        slug = f"{base}-{n}"; n += 1
    rec = {"title": title, "category": category or "New", "yield": clean(y or ""),
           "source": url, "ingredients": ings, "steps": steps, "notes": []}
    iu = image_url(r.get("image"))
    if iu:
        try:
            from PIL import Image, ImageOps
            im = Image.open(io.BytesIO(fetch(urllib.request.urljoin(url, iu), binary=True)))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((1000, 1000))
            im.save(os.path.join(data, "photos", slug + ".jpg"), "JPEG", quality=80, optimize=True)
            rec["image"] = f"photos/{slug}.jpg"
        except Exception as ex:  # a missing photo should not block the recipe
            print(f"warning: could not save photo ({ex})")
    json.dump(rec, open(os.path.join(rd, slug + ".json"), "w"), indent=1, ensure_ascii=False)
    print(f"Added '{title}' to '{rec['category']}' ({len(ings)} ingredients, {len(steps)} steps) as {slug}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        code = main(sys.argv[1].strip(), (sys.argv[2].strip() if len(sys.argv) > 2 else ""),
                    sys.argv[3] if len(sys.argv) > 3 else "data",
                    os.environ.get("RECIPE_JSON", ""))
    except Exception as ex:
        print(f"::error::Import failed: {type(ex).__name__}: {ex}")
        code = 1
    sys.exit(code)
