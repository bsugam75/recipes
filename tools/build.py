#!/usr/bin/env python3
"""Build the recipe site from data/recipes/*.json.  Usage: build.py <data_dir> <out_dir>"""
import hashlib, html, json, os, re, shutil, sys

BASE_URL = os.environ.get("BASE_URL", "https://bsugam75.github.io/recipes/")
SITE_TITLE = os.environ.get("SITE_TITLE", "Recipes")


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def ing_text(i):
    if "text" in i:
        return i["text"]
    return " ".join(x for x in (i.get("qty", ""), i.get("unit", ""), i.get("item", "")) if x)


CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e5e5ea;--acc:#b5532a;--card:#faf7f4}
@media(prefers-color-scheme:dark){:root{--bg:#000;--fg:#f5f5f7;--mut:#a1a1a6;--line:#2c2c2e;--acc:#ff9f6b;--card:#1c1c1e}}
*{box-sizing:border-box}
body{margin:0;font:17px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text",sans-serif;background:var(--bg);color:var(--fg);
 padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}
main{max-width:680px;margin:0 auto;padding:16px 18px 60px}
h1{font-size:30px;line-height:1.15;margin:.4em 0 .2em}
h2{font-size:20px;margin:1.6em 0 .5em;color:var(--acc)}
h3{font-size:15px;text-transform:uppercase;letter-spacing:.04em;color:var(--mut);margin:1.2em 0 .3em}
a{color:var(--acc);text-decoration:none}
.back{display:inline-block;margin:6px 0;font-size:16px}
.meta{color:var(--mut);margin:0 0 8px}
input[type=search]{width:100%;font:inherit;padding:11px 14px;border-radius:12px;border:1px solid var(--line);background:var(--card);color:var(--fg);margin:8px 0 4px}
.cat{margin-top:1.4em;font-size:13px;text-transform:uppercase;letter-spacing:.06em;color:var(--mut)}
ul.list{list-style:none;padding:0;margin:6px 0;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:var(--card)}
ul.list li+li{border-top:1px solid var(--line)}
ul.list a{display:block;padding:12px 14px;color:var(--fg)}
ul.ing{list-style:none;padding:0;margin:0}
ul.ing li{padding:7px 0;border-bottom:1px solid var(--line)}
ul.ing .q{font-weight:600;display:inline-block;min-width:4.4em}
ol.steps{padding-left:1.3em;margin:.2em 0}
ol.steps li{padding:5px 0}
.notes{background:var(--card);border-radius:12px;padding:10px 14px;margin-top:8px}
.hidden{display:none}
.hero{width:100%;max-height:420px;object-fit:cover;border-radius:14px;margin:6px 0 10px;display:block}
.top{display:flex;align-items:center;justify-content:space-between}
.editbtn{font:inherit;font-size:16px;color:var(--acc);background:none;border:0;padding:8px 4px}
.x{display:none;font:inherit;border:0;background:none;color:#d70015;font-size:20px;line-height:1;padding:10px 14px}
body.editing .x,body.editing .mv{display:block}
.mv{display:none;font:inherit;border:0;background:none;color:var(--acc);font-size:15px;padding:10px 6px}
ul.list li .mv{position:absolute;right:42px;top:50%;transform:translateY(-50%)}
.cat .mv{position:static;font-size:13px;text-transform:none;letter-spacing:0;padding:4px 8px}
ul.list li{position:relative}
ul.list li .x{position:absolute;right:0;top:50%;transform:translateY(-50%)}
.cat{display:flex;align-items:center;justify-content:space-between}
.cat .x{position:static;font-size:13px;text-transform:none;letter-spacing:0;padding:4px 8px}
.editonly{display:none;text-align:center;margin-top:28px;font-size:14px;color:var(--mut)}
body.editing .editonly{display:block}
.gone{display:none!important}
#toast{position:fixed;left:50%;bottom:calc(env(safe-area-inset-bottom) + 24px);transform:translateX(-50%);background:#1d1d1f;color:#fff;padding:10px 16px;border-radius:12px;font-size:15px;max-width:86%;opacity:0;transition:opacity .25s;pointer-events:none;z-index:9}
#toast.on{opacity:1}
@media print{.back,input{display:none}}
"""

EDIT_JS = r"""
(()=>{
const REPO='bsugam75/recipes',KEY='recipes_gh_token',PEND='recipes_pending';
const tok=()=>localStorage.getItem(KEY)||'';
let pend={};try{pend=JSON.parse(localStorage.getItem(PEND)||'{}')}catch(e){}
const now=Date.now();for(const k in pend){if(now-pend[k]>1800000)delete pend[k]}
const savePend=()=>localStorage.setItem(PEND,JSON.stringify(pend));
const sweep=()=>document.querySelectorAll('section.c').forEach(s=>s.classList.toggle('gone',!s.querySelector('li:not(.gone)')));
document.querySelectorAll('li[data-slug]').forEach(li=>{if(pend[li.dataset.slug])li.classList.add('gone')});sweep();savePend();
const toast=m=>{const t=document.getElementById('toast');t.textContent=m;t.classList.add('on');setTimeout(()=>t.classList.remove('on'),5000)};
const eb=document.getElementById('edit');
eb.onclick=()=>{const on=document.body.classList.toggle('editing');eb.textContent=on?'Done':'Edit'};
const exitEdit=()=>{document.body.classList.remove('editing');eb.textContent='Edit'};
document.getElementById('forget').onclick=e=>{e.preventDefault();localStorage.removeItem(KEY);toast('Saved token removed from this device')};
async function send(action,target,value){
 if(!tok()){const v=prompt('Paste your GitHub token (it stays on this device only):');if(!v)return false;localStorage.setItem(KEY,v.trim())}
 let r;try{r=await fetch('https://api.github.com/repos/'+REPO+'/actions/workflows/publish.yml/dispatches',{method:'POST',headers:{'Authorization':'Bearer '+tok(),'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'},body:JSON.stringify({ref:'main',inputs:{action:action,target:target,value:value||''}})})}
 catch(e){alert('No connection. Try again when you are online.');return false}
 if(r.status===204){exitEdit();return true}
 if(r.status===401||r.status===403||r.status===404){localStorage.removeItem(KEY);alert('GitHub rejected the token ('+r.status+'). Tap the delete button again to enter a new one.')}
 else alert('Request failed ('+r.status+').');
 return false}
const cats=()=>[...document.querySelectorAll('section.c .cat span')].map(s=>s.textContent);
document.addEventListener('click',async ev=>{
 const m=ev.target.closest('.mv');
 if(m){ev.preventDefault();
  if(m.dataset.rename!==undefined){
   const old=m.dataset.rename,nv=(prompt('Rename category "'+old+'" to:',old)||'').trim();
   if(!nv||nv===old)return;
   if(await send('rename_category',old,nv)){const sec=m.closest('section.c');sec.querySelector('.cat span').textContent=nv;sec.querySelectorAll('[data-cat],[data-rename]').forEach(e=>{if(e.dataset.cat!==undefined)e.dataset.cat=nv;if(e.dataset.rename!==undefined)e.dataset.rename=nv});toast('Renaming... the site updates in about a minute')}
   return}
  const li=m.closest('li'),list=cats(),cur=li.closest('section.c').querySelector('.cat span').textContent;
  const ans=(prompt('Move "'+li.dataset.title+'" to which category?\n\n'+list.map((c,i)=>(i+1)+') '+c).join('\n')+'\n\nType a number, or type a new category name:')||'').trim();
  if(!ans)return;
  const dest=/^\d+$/.test(ans)&&list[+ans-1]?list[+ans-1]:ans;
  if(dest===cur)return;
  if(await send('move_recipe',li.dataset.slug,dest)){
   const tgt=[...document.querySelectorAll('section.c')].find(s=>s.querySelector('.cat span').textContent===dest);
   if(tgt){tgt.querySelector('ul.list').appendChild(li);tgt.classList.remove('gone')}else{li.classList.add('gone');pend[li.dataset.slug]=Date.now();savePend()}
   sweep();toast(tgt?'Moving... the site updates in about a minute':'Moving to a new category... it appears in about a minute')}
  return}
 const b=ev.target.closest('.x');if(!b)return;ev.preventDefault();
 if(b.dataset.cat!==undefined){
  const sec=b.closest('section.c'),lis=[...sec.querySelectorAll('li[data-slug]')];
  if(!confirm('Delete the category "'+b.dataset.cat+'" and its '+lis.length+' recipe(s)? This cannot be undone.'))return;
  if(await send('delete_category',b.dataset.cat)){lis.forEach(li=>{pend[li.dataset.slug]=Date.now();li.classList.add('gone')});savePend();sweep();toast('Deleting category... the site updates in about a minute')}
 }else{
  const li=b.closest('li');
  if(!confirm('Delete "'+li.dataset.title+'"? This cannot be undone.'))return;
  if(await send('delete_recipe',li.dataset.slug)){pend[li.dataset.slug]=Date.now();li.classList.add('gone');savePend();sweep();toast('Deleting... the site updates in about a minute')}
 }
});
})();
"""

SEARCH_JS = """
const q=document.getElementById('q');
q.addEventListener('input',()=>{const v=q.value.trim().toLowerCase();
 document.querySelectorAll('ul.list li').forEach(li=>{li.classList.toggle('hidden',v&&!li.textContent.toLowerCase().includes(v))});
 document.querySelectorAll('section.c').forEach(s=>{s.classList.toggle('hidden',!s.querySelector('li:not(.hidden)'))});});
"""

HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{title}</title>
<link rel="manifest" href="{root}manifest.json">
<link rel="apple-touch-icon" href="{root}icon-180.png">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="{site}">
<meta name="theme-color" content="#b5532a">{og}
<style>{css}</style>{extra}</head><body><main>"""

FOOT = """</main><script>
if('serviceWorker' in navigator){{navigator.serviceWorker.register('{root}sw.js').catch(()=>{{}})}}
</script>{js}</body></html>"""


def e(s):
    return html.escape(s, quote=True)


def recipe_ld(r, url, img=None):
    ing = [ing_text(i) for i in r["ingredients"] if "group" not in i]
    instr, sec = [], None
    for s in r["steps"]:
        if "group" in s:
            sec = {"@type": "HowToSection", "name": s["group"], "itemListElement": []}
            instr.append(sec)
        else:
            step = {"@type": "HowToStep", "text": s["text"]}
            (sec["itemListElement"] if sec else instr).append(step)
    ld = {"@context": "https://schema.org", "@type": "Recipe", "name": r["title"],
          "url": url, "recipeCategory": r["category"], "recipeIngredient": ing,
          "recipeInstructions": instr}
    if img:
        ld["image"] = [BASE_URL + img]
    if r["yield"]:
        ld["recipeYield"] = r["yield"]
    if r["notes"]:
        ld["description"] = " ".join(r["notes"])
    return ld


def recipe_page(r, slug, img=None):
    url = BASE_URL + f"r/{slug}.html"
    ld = json.dumps(recipe_ld(r, url, img), ensure_ascii=False).replace("</", "<\\/")
    extra = f'<script type="application/ld+json">{ld}</script>'
    og = f'<meta property="og:image" content="{BASE_URL}{img}">' if img else ""
    o = [HEAD.format(title=e(r["title"]), root="../", site=e(SITE_TITLE), css=CSS, extra=extra, og=og)]
    o.append(f'<a class="back" href="../index.html">‹ All recipes</a><h1>{e(r["title"])}</h1>')
    if img:
        o.append(f'<img class="hero" src="../{img}" alt="{e(r["title"])}">')
    o.append(f'<p class="meta">{e(r["category"])}' + (f' · Yield: {e(r["yield"])}' if r["yield"] else "") + "</p>")
    if r.get("source"):
        host = re.sub(r"^https?://(www\.)?", "", r["source"]).split("/")[0]
        o.append(f'<p class="meta">Source: <a href="{e(r["source"])}">{e(host)}</a></p>')
    if r["ingredients"]:
        o.append("<h2>Ingredients</h2>")
        open_ul = False
        for i in r["ingredients"]:
            if "group" in i:
                if open_ul: o.append("</ul>")
                o.append(f'<h3>{e(i["group"])}</h3><ul class="ing">'); open_ul = True
            else:
                if not open_ul: o.append('<ul class="ing">'); open_ul = True
                if "text" in i:
                    o.append(f'<li>{e(i["text"])}</li>')
                else:
                    q = " ".join(x for x in (i["qty"], i["unit"]) if x)
                    o.append(f'<li><span class="q">{e(q)}</span> {e(i["item"])}</li>')
        if open_ul: o.append("</ul>")
    if r["steps"]:
        o.append("<h2>Instructions</h2>")
        open_ol = False
        for s in r["steps"]:
            if "group" in s:
                if open_ol: o.append("</ol>")
                o.append(f'<h3>{e(s["group"])}</h3><ol class="steps">'); open_ol = True
            else:
                if not open_ol: o.append('<ol class="steps">'); open_ol = True
                o.append(f'<li>{e(s["text"])}</li>')
        if open_ol: o.append("</ol>")
    if r["notes"]:
        o.append('<h2>Notes</h2><div class="notes">' + "".join(f"<p>{e(n)}</p>" for n in r["notes"]) + "</div>")
    o.append(FOOT.format(root="../", js=""))
    return "".join(o)


def index_page(cats, slugs):
    o = [HEAD.format(title=e(SITE_TITLE), root="", site=e(SITE_TITLE), css=CSS, extra="", og="")]
    o.append(f'<div class="top"><h1>{e(SITE_TITLE)}</h1><button id="edit" class="editbtn">Edit</button></div>')
    o.append('<input id="q" type="search" placeholder="Search recipes" autocomplete="off">')
    for c in cats:
        if not c["recipes"]: continue
        o.append(f'<section class="c"><div class="cat"><span>{e(c["name"])}</span>'
                 f'<span><button class="mv" data-rename="{e(c["name"])}">Rename</button>'
                 f'<button class="x" data-cat="{e(c["name"])}">Delete category</button></span></div><ul class="list">')
        for r in c["recipes"]:
            sl = slugs[id(r)]
            o.append(f'<li data-slug="{e(sl)}" data-title="{e(r["title"])}"><a href="r/{sl}.html">{e(r["title"])}</a>'
                     f'<button class="mv">Move</button><button class="x" aria-label="Delete {e(r["title"])}">\u2715</button></li>')
        o.append("</ul></section>")
    o.append('<p class="editonly"><a href="#" id="forget">Forget saved token on this device</a></p><div id="toast"></div>')
    o.append(FOOT.format(root="", js=f"<script>{SEARCH_JS}</script><script>{EDIT_JS}</script>"))
    return "".join(o)


def make_icon(path, size):
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (size, size), "#b5532a")
    d = ImageDraw.Draw(im)
    s = size
    # simple chef-hat-ish cake glyph: plate + cake + candle
    d.rounded_rectangle((s*.18, s*.55, s*.82, s*.80), s*.05, fill="#fff")
    d.rounded_rectangle((s*.26, s*.38, s*.74, s*.58), s*.05, fill="#ffe3d0")
    d.rectangle((s*.48, s*.22, s*.52, s*.38), fill="#fff")
    d.ellipse((s*.47, s*.15, s*.53, s*.23), fill="#ffd166")
    im.save(path)


def load(data):
    cfg = {}
    cp = os.path.join(data, "config.json")
    if os.path.exists(cp):
        cfg = json.load(open(cp))
    recipes = []
    rd = os.path.join(data, "recipes")
    for fn in sorted(os.listdir(rd)):
        if fn.endswith(".json"):
            r = json.load(open(os.path.join(rd, fn)))
            r["_slug"] = fn[:-5]
            for k in ("yield", "source"):
                r.setdefault(k, "")
            for k in ("ingredients", "steps", "notes"):
                r.setdefault(k, [])
            recipes.append(r)
    order = cfg.get("categories", [])
    names = sorted({r["category"] for r in recipes}, key=lambda n: (order.index(n) if n in order else 999, n.lower()))
    cats = [{"name": n, "recipes": sorted([r for r in recipes if r["category"] == n], key=lambda r: r["title"].lower())} for n in names]
    return cats


def main(data, out):
    cats = load(data)
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(out):
        if name == ".git":
            continue
        p = os.path.join(out, name)
        shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(os.path.join(out, "r")); os.makedirs(os.path.join(out, "img"))
    slugs, files = {}, []
    for c in cats:
        for r in c["recipes"]:
            s = r["_slug"]; slugs[id(r)] = s
            img = None
            if r.get("image"):
                src = os.path.join(data, r["image"])
                if os.path.exists(src):
                    img = f"img/{s}.jpg"
                    shutil.copy(src, os.path.join(out, img)); files.append(img)
            with open(os.path.join(out, "r", s + ".html"), "w") as f:
                f.write(recipe_page(r, s, img))
            files.append(f"r/{s}.html")
    with open(os.path.join(out, "index.html"), "w") as f:
        f.write(index_page(cats, slugs))
    json.dump([c["name"] for c in cats] + ["+ New category..."], open(os.path.join(out, "categories.json"), "w"))
    json.dump({"categories": [c["name"] for c in cats],
               "recipes": [{"slug": r["_slug"], "title": r["title"], "category": c["name"],
                            "image": (f"img/{r['_slug']}.jpg" if r.get("image") else None)}
                           for c in cats for r in c["recipes"]]},
              open(os.path.join(out, "recipes.json"), "w"), ensure_ascii=False)
    for sz in (180, 192, 512):
        make_icon(os.path.join(out, f"icon-{sz}.png"), sz)
    json.dump({"name": SITE_TITLE, "short_name": SITE_TITLE, "start_url": "./index.html",
               "scope": "./", "display": "standalone", "background_color": "#ffffff",
               "theme_color": "#b5532a",
               "icons": [{"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
                         {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"}]},
              open(os.path.join(out, "manifest.json"), "w"), indent=1)
    precache = ["./", "index.html", "manifest.json", "icon-180.png"] + files
    h = hashlib.sha1()
    for p in precache:
        h.update(open(os.path.join(out, p if p != "./" else "index.html"), "rb").read())
    ver = h.hexdigest()[:10]
    with open(os.path.join(out, "sw.js"), "w") as f:
        f.write(f"""const CACHE='recipes-{ver}';
const FILES={json.dumps(precache)};
self.addEventListener('install',e=>{{e.waitUntil(caches.open(CACHE).then(c=>Promise.all(FILES.map(f=>c.add(new Request(f,{{cache:'reload'}}))))).then(()=>self.skipWaiting()))}});
self.addEventListener('activate',e=>{{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()))}});
// Network first (fresh when online, 4s timeout), cache fallback so it still works offline.
self.addEventListener('fetch',e=>{{if(e.request.method!=='GET')return;
 e.respondWith((async()=>{{
  const c=await caches.open(CACHE);
  try{{
   const r=await Promise.race([fetch(e.request,{{cache:'reload'}}),new Promise((_,rej)=>setTimeout(()=>rej(new Error('slow')),4000))]);
   if(r&&r.ok&&e.request.url.startsWith(self.location.origin))c.put(e.request,r.clone());
   return r;
  }}catch(err){{
   const hit=await c.match(e.request,{{ignoreSearch:true}});
   if(hit)return hit;
   throw err;
  }}
 }})())}});
""")
    open(os.path.join(out, ".nojekyll"), "w").close()
    print(f"Built {sum(len(c['recipes']) for c in cats)} recipes in {len(cats)} categories -> {out} (cache v{ver})")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
