#!/usr/bin/env python3
"""Manage recipes.  Run from the repo root.

  manage.py list
  manage.py move <slug> <category>
  manage.py rename-category <old> <new>
  manage.py delete <slug>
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
        slug, cat = args[0], " ".join(args[1:])
        recs[slug]["category"] = cat; save(slug, recs[slug]); print(f"{slug} -> {cat}")
    elif cmd == "rename-category":
        old, new = args
        n = 0
        for s, r in recs.items():
            if r["category"] == old:
                r["category"] = new; save(s, r); n += 1
        if os.path.exists(cfg_path()):
            c = json.load(open(cfg_path()))
            c["categories"] = [new if x == old else x for x in c.get("categories", [])]
            json.dump(c, open(cfg_path(), "w"), indent=1)
        print(f"renamed {n} recipes")
    elif cmd == "delete":
        slug = args[0]
        r = recs[slug]
        os.remove(os.path.join(R, slug + ".json"))
        if r.get("image") and not any(o.get("image") == r["image"] for s, o in recs.items() if s != slug):
            try:
                os.remove(os.path.join(D, r["image"]))
            except FileNotFoundError:
                pass
        print(f"deleted {slug}")
    elif cmd == "order":
        json.dump({"categories": args}, open(cfg_path(), "w"), indent=1); print("order saved")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
