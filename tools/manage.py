#!/usr/bin/env python3
"""Manage recipes.  Run from the repo root.

  manage.py list
  manage.py move <slug> <category>
  manage.py rename-category <old> <new>
  manage.py delete <slug>
  manage.py delete-category <category>   (deletes the category and all its recipes)
  manage.py order <cat1> <cat2> ...      (category display order)
"""
import json, os, sys

D = "data"
R = os.path.join(D, "recipes")


def load():
    out = {}
    for fn in sorted(os.listdir(R)):
        if fn.endswith(".json"):
            out[fn[:-5]] = json.load(open(os.path.join(R, fn)))
    return out


def save(slug, rec):
    json.dump(rec, open(os.path.join(R, slug + ".json"), "w"), indent=1, ensure_ascii=False)


def cfg_path():
    return os.path.join(D, "config.json")


def delete_slug(recs, slug):
    if slug not in recs:
        sys.exit(f"no such recipe: {slug}")
    r = recs.pop(slug)
    os.remove(os.path.join(R, slug + ".json"))
    img = r.get("image")
    if img and not any(o.get("image") == img for o in recs.values()):
        try:
            os.remove(os.path.join(D, img))
        except FileNotFoundError:
            pass
    print(f"deleted {slug}")


def main(a):
    if not a:
        sys.exit(__doc__)
    cmd, args, recs = a[0], a[1:], load()
    if cmd == "list":
        cats = {}
        for s, r in recs.items():
            cats.setdefault(r["category"], []).append(s)
        for c in sorted(cats):
            print(f"{c}:")
            for s in cats[c]:
                print(f"   {s}  ({recs[s]['title']})")
    elif cmd == "move":
        slug, cat = args[0], " ".join(args[1:]).strip()
        if slug not in recs or not cat:
            sys.exit("usage: move <existing slug> <category>")
        recs[slug]["category"] = cat; save(slug, recs[slug]); print(f"{slug} -> {cat}")
    elif cmd == "rename-category":
        old, new = args[0], " ".join(args[1:]).strip()
        if not new:
            sys.exit("usage: rename-category <old> <new>")
        n = 0
        for s, r in recs.items():
            if r["category"] == old:
                r["category"] = new; save(s, r); n += 1
        if os.path.exists(cfg_path()):
            c = json.load(open(cfg_path()))
            c["categories"] = list(dict.fromkeys(new if x == old else x for x in c.get("categories", [])))
            json.dump(c, open(cfg_path(), "w"), indent=1)
        print(f"renamed {n} recipes")
    elif cmd == "delete":
        delete_slug(recs, args[0])
    elif cmd == "delete-category":
        name = " ".join(args).strip()
        victims = [sl for sl, r in recs.items() if r["category"] == name]
        if not name or not victims:
            sys.exit(f"no recipes in category '{name}'")
        for sl in victims:
            delete_slug(recs, sl)
        if os.path.exists(cfg_path()):
            c = json.load(open(cfg_path()))
            c["categories"] = [x for x in c.get("categories", []) if x != name]
            json.dump(c, open(cfg_path(), "w"), indent=1)
        print(f"deleted category '{name}' ({len(victims)} recipes)")
    elif cmd == "order":
        json.dump({"categories": args}, open(cfg_path(), "w"), indent=1); print("order saved")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
