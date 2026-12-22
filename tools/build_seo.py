"""Pages Google de BasketSpot : une page par ville (terrains + clubs), une par département,
un index France, plus sitemap.xml et robots.txt. Lit data/terrains.js et data/clubs.js.
Usage : python3 tools/build_seo.py"""
import json, os, re, shutil, html, unicodedata, collections, math

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = 'https://basketspot.fr/'
OUT = 'basket'
E = lambda x: html.escape(str(x or ''))

DEPS = {'01':'Ain','02':'Aisne','03':'Allier','04':'Alpes-de-Haute-Provence','05':'Hautes-Alpes','06':'Alpes-Maritimes','07':'Ardèche','08':'Ardennes','09':'Ariège','10':'Aube','11':'Aude','12':'Aveyron','13':'Bouches-du-Rhône','14':'Calvados','15':'Cantal','16':'Charente','17':'Charente-Maritime','18':'Cher','19':'Corrèze','2A':'Corse-du-Sud','2B':'Haute-Corse','21':"Côte-d'Or",'22':"Côtes-d'Armor",'23':'Creuse','24':'Dordogne','25':'Doubs','26':'Drôme','27':'Eure','28':'Eure-et-Loir','29':'Finistère','30':'Gard','31':'Haute-Garonne','32':'Gers','33':'Gironde','34':'Hérault','35':'Ille-et-Vilaine','36':'Indre','37':'Indre-et-Loire','38':'Isère','39':'Jura','40':'Landes','41':'Loir-et-Cher','42':'Loire','43':'Haute-Loire','44':'Loire-Atlantique','45':'Loiret','46':'Lot','47':'Lot-et-Garonne','48':'Lozère','49':'Maine-et-Loire','50':'Manche','51':'Marne','52':'Haute-Marne','53':'Mayenne','54':'Meurthe-et-Moselle','55':'Meuse','56':'Morbihan','57':'Moselle','58':'Nièvre','59':'Nord','60':'Oise','61':'Orne','62':'Pas-de-Calais','63':'Puy-de-Dôme','64':'Pyrénées-Atlantiques','65':'Hautes-Pyrénées','66':'Pyrénées-Orientales','67':'Bas-Rhin','68':'Haut-Rhin','69':'Rhône','70':'Haute-Saône','71':'Saône-et-Loire','72':'Sarthe','73':'Savoie','74':'Haute-Savoie','75':'Paris','76':'Seine-Maritime','77':'Seine-et-Marne','78':'Yvelines','79':'Deux-Sèvres','80':'Somme','81':'Tarn','82':'Tarn-et-Garonne','83':'Var','84':'Vaucluse','85':'Vendée','86':'Vienne','87':'Haute-Vienne','88':'Vosges','89':'Yonne','90':'Territoire de Belfort','91':'Essonne','92':'Hauts-de-Seine','93':'Seine-Saint-Denis','94':'Val-de-Marne','95':"Val-d'Oise",'971':'Guadeloupe','972':'Martinique','973':'Guyane','974':'La Réunion','975':'Saint-Pierre-et-Miquelon','976':'Mayotte','977':'Saint-Barthélemy','978':'Saint-Martin','987':'Polynésie française','988':'Nouvelle-Calédonie'}

def load(path, var):
    s = open(os.path.join(ROOT, path), encoding='utf-8').read()
    return json.loads(s.split(var + '=', 1)[1].strip().rstrip(';'))

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')

def dep_of_cp(cp):
    cp = str(cp or '')
    if cp[:2] in ('97', '98'): return cp[:3]
    if cp[:2] == '20': return '2A' if cp < '20200' else '2B'
    return cp[:2]

def title_fr(s):
    small = {'de','du','des','la','le','les','et','à','au','aux','d','l','en','sur','sous'}
    out = []
    for i, w in enumerate(re.sub(r'\s+', ' ', str(s or '')).strip().lower().split(' ')):
        out.append(w if (i and w in small) else re.sub(r"(^|[-'’])(\w)", lambda m: m.group(1) + m.group(2).upper(), w))
    return ' '.join(out)

def city_base(c):
    return re.sub(r'\s+\d+(e|er)(\s+arrondissement)?$', '', (c or '').strip(), flags=re.I)

CSS = """*{box-sizing:border-box}body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f7f4ef;color:#182B2E;line-height:1.5}
main{max-width:760px;margin:0 auto;padding:20px 18px 60px}a{color:#B8361F}
header{display:flex;align-items:center;gap:10px}header a{display:flex;align-items:center;gap:9px;font-weight:800;text-decoration:none;color:#182B2E;font-size:20px}
header img{width:34px;height:34px;border-radius:9px}header span{color:#D2432F}
h1{font-size:26px;line-height:1.2;margin:22px 0 6px}h2{font-size:18px;margin:26px 0 8px}.sub{color:#5b6b6c;margin:0 0 14px}
.card{background:#fff;border:1px solid #ece4d8;border-radius:14px;padding:14px 16px;margin:12px 0}
.pill{display:inline-block;background:#f7f4ef;border:1px solid #ece4d8;border-radius:8px;padding:1px 8px;margin:2px 4px 2px 0;font-size:12.5px;font-weight:600}
.pill.r{background:#fbe9e5;border-color:#f3c9bf;color:#9b2c19}
.cta{display:inline-block;background:#D2432F;color:#fff;border-radius:12px;padding:12px 18px;font-weight:700;text-decoration:none;margin:6px 0}
ul{padding-left:0;list-style:none;margin:0}li{padding:9px 0;border-bottom:1px solid #f0eae0}li:last-child{border-bottom:0}
li small{color:#6b7a7b}.cols{columns:2;column-gap:24px}.cols li{break-inside:avoid;padding:5px 0;border:0}
footer{color:#7b8a8b;font-size:12.5px;margin-top:34px}@media(max-width:520px){.cols{columns:1}}"""

def page(title, desc, canon, body, ld=None, depth=1):
    up = '../' * depth
    ld_tag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>' if ld else ''
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{canon}">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{canon}"><meta property="og:type" content="website"><meta property="og:image" content="{BASE}og-image.png"><meta property="og:site_name" content="BasketSpot"><meta property="og:locale" content="fr_FR"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.ico" sizes="48x48"><link rel="icon" href="/icons/favicon.svg" type="image/svg+xml"><meta name="theme-color" content="#D2432F"><style>{CSS}</style>{ld_tag}</head><body><main>
<header><a href="{up}"><img src="/icons/favicon-96.png" alt="" width="34" height="34">Basket<span>Spot</span></a></header>{body}
<footer>Terrains : recensement des équipements sportifs (Data ES, ministère des Sports, Licence Ouverte 2.0). Clubs : répertoire SIRENE (INSEE), liste non officielle à vérifier auprès des clubs. BasketSpot est un projet indépendant, non affilié à la FFBB. <a href="{up}cgu.html">CGU</a> · <a href="{up}confidentialite.html">Confidentialité</a></footer></main></body></html>"""

KIND = {'2905': '3x3'}
def terrain_kind(r):
    if r.get('equip_type_code') == '2905': return '3x3'
    if re.search(r'(^|\s)couvert|intérieur|découvrable', r.get('equip_nature') or '', re.I): return 'Couvert'
    return 'Playground'

def terrain_li(r):
    n = r.get('n') or 1
    name = title_fr(r.get('inst_nom') or r.get('equip_nom') or 'Terrain de basket')
    addr = title_fr(r.get('inst_adresse') or '')
    pills = f'<span class="pill r">{terrain_kind(r)}</span>'
    if n > 1: pills += f'<span class="pill">{n} terrains</span>'
    if str(r.get('equip_eclair')) == 'true': pills += '<span class="pill">Éclairé</span>'
    if str(r.get('equip_acc_libre')) == 'true': pills += '<span class="pill">Accès libre</span>'
    if r.get('equip_sol'): pills += f'<span class="pill">Sol : {E(r["equip_sol"].lower())}</span>'
    return (f'<li><a href="../?terrain={E(r["equip_numero"])}"><b>{E(name)}</b></a>'
            f'{("<br><small>" + E(addr) + "</small>") if addr else ""}<br>{pills}</li>')

def club_li(c):
    return f'<li><a href="../?club={E(c["id"])}"><b>{E(c["name"])}</b></a><br><small>{E((c["gyms"][0]["name"] + ", " + c["gyms"][0]["address"] + ", ") if c.get("gyms") else "")}{E(c["city"])}</small></li>'

def dist(a, b):
    return math.hypot(a[0] - b[0], (a[1] - b[1]) * math.cos(math.radians(a[0])))

def build():
    T = load('data/terrains.js', 'window.BS_DATAES')
    C = load('data/clubs.js', 'window.BS_CLUBS')
    out = os.path.join(ROOT, OUT)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    cities = {}
    def get(name, dep):
        k = (slug(city_base(name)), dep)
        if k not in cities: cities[k] = {'name': title_fr(city_base(name)) if name.isupper() else city_base(name), 'dep': dep, 't': [], 'c': [], 'pts': []}
        return cities[k]
    for r in T:
        dep = dep_of_cp(r.get('inst_cp'))
        if dep not in DEPS or not r.get('new_name'): continue
        ci = get(r['new_name'], dep); ci['t'].append(r)
        co = r.get('equip_coordonnees') or {}
        if co.get('lat') is not None: ci['pts'].append((co['lat'], co['lon']))
    for c in C:
        dep = c['dep'] if c['dep'] in DEPS else dep_of_cp(c.get('postcode'))
        if dep not in DEPS: continue
        ci = get(c['city'], dep); ci['c'].append(c)
        if c.get('lat') is not None and not ci['pts']: ci['pts'].append((c['lat'], c['lon']))
    for ci in cities.values():
        ci['nt'] = sum(r.get('n') or 1 for r in ci['t'])
        ci['ctr'] = (sum(p[0] for p in ci['pts']) / len(ci['pts']), sum(p[1] for p in ci['pts']) / len(ci['pts'])) if ci['pts'] else None
        ci['page'] = len(ci['t']) + len(ci['c']) >= 2
        ci['slug'] = slug(ci['name']) + '-' + ci['dep'].lower()
    urls = []
    bydep = collections.defaultdict(list)
    for ci in cities.values(): bydep[ci['dep']].append(ci)
    paged = [ci for ci in cities.values() if ci['page']]
    # Pages ville
    for ci in paged:
        name, dep = ci['name'], ci['dep']; dname = DEPS[dep]
        near = sorted((x for x in paged if x is not ci and x['ctr'] and ci['ctr'] and dist(x['ctr'], ci['ctr']) < 0.35), key=lambda x: dist(x['ctr'], ci['ctr']))[:8]
        nt, nc = ci['nt'], len(ci['c'])
        parts = []
        if nt: parts.append(f'{nt} terrain{"s" if nt > 1 else ""} de basket')
        if nc: parts.append(f'{nc} club{"s" if nc > 1 else ""}')
        resume = ' et '.join(parts)
        centre = f'../?centre={ci["ctr"][0]:.5f},{ci["ctr"][1]:.5f},14' if ci['ctr'] else '../'
        body = f'<h1>Terrains et clubs de basket à {E(name)}</h1><p class="sub">{E(resume)} à {E(name)} ({E(dep)}) · <a href="departement-{slug(dname)}-{dep.lower()}.html">{E(dname)}</a></p>'
        body += f'<a class="cta" href="{centre}">Voir la carte de {E(name)}</a>'
        if ci['t']:
            ts = sorted(ci['t'], key=lambda r: (terrain_kind(r) != '3x3', title_fr(r.get('inst_nom') or '')))
            body += f'<h2>Où jouer au basket à {E(name)}</h2><div class="card"><ul>{"".join(terrain_li(r) for r in ts)}</ul></div>'
        if ci['c']:
            body += f'<h2>Clubs de basket à {E(name)}</h2><div class="card"><ul>{"".join(club_li(c) for c in sorted(ci["c"], key=lambda c: c["name"]))}</ul></div>'
        if near:
            body += '<h2>Aux alentours</h2><div class="card"><ul class="cols">' + ''.join(f'<li><a href="{x["slug"]}.html">{E(x["name"])}</a> <small>({x["nt"]} terrain{"s" if x["nt"] > 1 else ""}, {len(x["c"])} club{"s" if len(x["c"]) > 1 else ""})</small></li>' for x in near) + '</ul></div>'
        body += '<div class="card"><b>Un terrain manque ?</b><br>Ajoute-le en deux clics dans l\'appli BasketSpot : il apparaîtra sur la carte pour tous les joueurs.<br><a href="../">Ouvrir BasketSpot</a></div>'
        canon = f'{BASE}{OUT}/{ci["slug"]}.html'
        title = f'Terrain de basket à {name} : playgrounds et clubs ({dep})'
        desc = f'{resume[:1].upper() + resume[1:]} à {name} : adresses, terrains 3x3, éclairage, accès libre et clubs. Carte gratuite BasketSpot.'
        ld = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
            {'@type': 'ListItem', 'position': 1, 'name': 'BasketSpot', 'item': BASE},
            {'@type': 'ListItem', 'position': 2, 'name': dname, 'item': f'{BASE}{OUT}/departement-{slug(dname)}-{dep.lower()}.html'},
            {'@type': 'ListItem', 'position': 3, 'name': name, 'item': canon}]}
        open(os.path.join(out, ci['slug'] + '.html'), 'w', encoding='utf-8').write(page(title, desc, canon, body, ld, depth=1)); urls.append(canon)
    # Pages département
    deps = sorted(bydep.items(), key=lambda kv: (len(kv[0]), kv[0]))
    rows = []
    for dep, cl in deps:
        dname = DEPS[dep]; fn = f'departement-{slug(dname)}-{dep.lower()}.html'
        nt = sum(x['nt'] for x in cl); nc = sum(len(x['c']) for x in cl)
        rows.append((dep, dname, fn, nt, nc))
        cl = sorted(cl, key=lambda x: -(x['nt'] + len(x['c'])))
        def lnk(x): return (f'<a href="{x["slug"]}.html">{E(x["name"])}</a>' if x['page'] else E(x['name'])) + f' <small>({x["nt"]} t., {len(x["c"])} c.)</small>'
        top = ''.join(f'<li>{lnk(x)}</li>' for x in cl)
        body = (f'<h1>Basket en {E(dname)} ({E(dep)}) : terrains et clubs</h1><p class="sub">{nt} terrains de basket et {nc} clubs dans {len(cl)} commune{"s" if len(cl) > 1 else ""}</p>'
                f'<a class="cta" href="index.html">Tous les départements</a><h2>Par ville</h2><div class="card"><ul class="cols">{top}</ul></div>'
                '<p class="sub" style="font-size:13px">t. = terrains, c. = clubs.</p>')
        canon = f'{BASE}{OUT}/{fn}'
        open(os.path.join(out, fn), 'w', encoding='utf-8').write(page(f'Terrains et clubs de basket en {dname} ({dep})', f'{nt} terrains de basket (playgrounds, 3x3) et {nc} clubs en {dname}, ville par ville. Carte gratuite BasketSpot.', canon, body, depth=1)); urls.append(canon)
    idx = ''.join(f'<li><a href="{fn}">{E(n)}</a> <small>({E(d)} · {nt} terrains, {nc} clubs)</small></li>' for d, n, fn, nt, nc in rows)
    tot_t = sum(r[3] for r in rows); tot_c = sum(r[4] for r in rows)
    open(os.path.join(out, 'index.html'), 'w', encoding='utf-8').write(page(
        'Terrains et clubs de basket en France, par département',
        f'{tot_t} terrains de basket et {tot_c} clubs partout en France : trouve un playground, un terrain 3x3 ou un club près de chez toi.',
        f'{BASE}{OUT}/', f'<h1>Terrains et clubs de basket en France</h1><p class="sub">{tot_t} terrains et {tot_c} clubs, par département</p><a class="cta" href="../">Ouvrir la carte</a><div class="card"><ul class="cols">{idx}</ul></div>', depth=1))
    urls = [BASE, f'{BASE}{OUT}/', BASE + 'espace-clubs.html'] + urls + [BASE + 'cgu.html', BASE + 'confidentialite.html']
    open(os.path.join(ROOT, 'sitemap.xml'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{u}</loc></url>\n' for u in urls) + '</urlset>\n')
    open(os.path.join(ROOT, 'robots.txt'), 'w').write(f'User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n')
    print(len(paged), 'pages ville,', len(rows), 'départements,', len(urls), 'URLs')

if __name__ == '__main__':
    build()
