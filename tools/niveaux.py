#!/usr/bin/env python3
"""Niveaux des équipes et classements : fabrique data/niveaux.js.

  python3 tools/niveaux.py             relit Wikipédia (LFB, LF2) et refait data/niveaux.js, puis VERSION de sw.js
  python3 tools/niveaux.py --sans-reseau   garde les classements déjà publiés, reprend seulement tools/niveaux.csv

Sources, toutes réutilisables ou publiées par le club lui-même (jamais le serveur de la FFBB) :
  tools/niveaux.csv   un club par ligne : id ; niveaux séparés par des espaces ; confirme ; page où le niveau a été lu
                      confirme = « oui » quand la page affiche la saison en cours, sinon « non » (signalé sur la fiche)
  Wikipédia           résultats de LFB et de LF2 (CC BY-SA 4.0) ; le classement est calculé à partir de ces résultats
"""
import csv
import datetime
import itertools
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
import clubs as outil_clubs
import build_seo as seo

SAISON = '2026-2027'
SORTIE, RELEVES = (os.path.join(seo.ROOT, *p) for p in (('data', 'niveaux.js'), ('tools', 'niveaux.csv')))
SENIORS = ('BE E2 LFB LF2 NM1 NM2 NM3 NF1 NF2 NF3 PNM PNF RM1 RM2 RM3 RM RF1 RF2 RF3 RF '
           'PRM PRF DM1 DM2 DM3 DM4 DM DF1 DF2 DF3 DF').split()
JEUNES = re.compile(r'^U(11|13|15|18|21)[MFX]-[NRD]$')
MOIS = {m: i for i, m in enumerate('janvier février mars avril mai juin juillet août septembre octobre novembre décembre'.split(), 1)}

# Nom dans l'en-tête du tableau Wikipédia : nom affiché, id du club dans data/clubs.js (None = absent de la carte).
CHAMPIONNATS = [
    {'code': 'LFB', 'page': 'Championnat de France féminin de basket-ball 2026-2027', 'equipes': {
        'ANG': ('Angers', '497845214'), 'BOU': ('Bourges', '775020472'), 'CHV': ('Charleville-Mézières', '533694139'),
        'CHN': ('Charnay', '408744779'), 'CHT': ('Chartres', '380007633'), 'LDR': ('Landerneau', '345043079'),
        'LDS': ('Basket Landes', '479904575'), 'LTM': ('La Tronche-Meylan', '437484496'),
        'LAT': ('Lattes-Montpellier', '442172953'), 'LYO': ('Lyon ASVEL', 'wp-ldlc-asvel-feminin'),
        'TOU': ('Toulouse', '504082421'), 'VIL': ("Villeneuve-d'Ascq", '384561734')}},
    {'code': 'LF2', 'page': 'Championnat de France féminin de basket-ball de deuxième division 2026-2027', 'equipes': {
        'Aul.': ('Aulnoye-Aymeries', 'wp-as-aulnoye-aymeries'), 'Fey.': ('Feytiat', '810460873'),
        'Gei.': ('Geispolsheim', '889963393'), 'Mona.': ('Monaco', None), 'Mond.': ('Mondeville', '432399574'),
        'Mont.': ('Montbrison', '383257359'), 'Nice': ('Nice', '528211576'), 'PFBB': ('Pôle France', None),
        'Rei.': ('Champagne Basket', '413814955'), 'Roc.': ('Roche Vendée', '408643799'), 'Rou.': ('Rouen', None),
        'StA': ('Saint-Amand', '514375732'), 'Tri.': ('Trith-Saint-Léger', '393112362'), 'Voi.': ('Voiron', '790367932')}},
]


def lien(page):
    return 'https://fr.wikipedia.org/wiki/' + urllib.parse.quote(page.replace(' ', '_'), safe="'()")


def lire_page(page):
    """Texte source d'un article de Wikipédia."""
    q = urllib.parse.urlencode({'action': 'query', 'titles': page, 'prop': 'revisions', 'rvprop': 'content',
                                'rvslots': 'main', 'format': 'json', 'formatversion': 2})
    req = urllib.request.Request('https://fr.wikipedia.org/w/api.php?' + q,
                                 headers={'User-Agent': 'BasketSpot/1.0 (https://basketspot.fr)'})
    for essai in range(5):
        try:
            rev = json.load(urllib.request.urlopen(req, timeout=30))['query']['pages'][0]['revisions'][0]
            return rev['slots']['main']['content']
        except urllib.error.HTTPError as e:
            if e.code != 429:
                raise
            time.sleep(int(e.headers.get('Retry-After') or 5))
    sys.exit('Wikipédia est occupé : réessayer plus tard.')


def cible(texte):
    """Article visé par le premier lien [[article|nom]] d'une cellule."""
    m = re.search(r'\[\[([^]|]+)', texte)
    return m.group(1).strip().lower() if m else ''


def resultats(texte, champ):
    """{(domicile, extérieur): (points, points)} et date de mise à jour, lus dans le tableau croisé."""
    bloc = texte[re.search(r'\{\{Basket résultat début', texte).start():]
    bloc = bloc.split('\n==')[0]
    debut, *lignes = re.split(r'(?i)\{\{basket résultat\s*(?=\|)', bloc)
    maj = re.search(r'\{\{date\|(\d+)-(\d+)-(\d{4})', debut)
    codes = [c.strip() for c in re.findall(r'\[\[[^]|]+\|([^]]+)\]\]', debut)]
    if codes != list(champ['equipes']):
        sys.exit(f"{champ['code']} : équipes inattendues {codes}")
    if len(lignes) != len(codes):
        sys.exit(f"{champ['code']} : {len(lignes)} lignes pour {len(codes)} équipes")
    scores = {}
    for dom, ligne in zip(codes, lignes):
        ligne = re.sub(r'\{\{[^{}]*\}\}', '', re.sub(r'\[\[[^]]*\]\]', '', ligne))
        cases = re.findall(r'(\d+|-|XXX)\s*\|\s*(\d+|-|XXX)', ligne)
        if len(cases) != len(codes) or cases[codes.index(dom)][0] != 'XXX':
            sys.exit(f"{champ['code']} : ligne {dom} illisible ({len(cases)} cases)")
        for ext, (a, b) in zip(codes, cases):
            if a.isdigit() and b.isdigit():
                scores[dom, ext] = (int(a), int(b))
    return scores, '-'.join(maj.group(3, 2, 1))


def classement(codes, scores):
    """2 points par victoire, 1 par défaite ; à égalité : confrontations directes, puis différence de points."""
    def bilan(equipes):
        b = {e: [0, 0, 0, 0] for e in equipes}  # points, victoires, défaites, différence
        for (d, x), (a, c) in scores.items():
            if d in b and x in b:
                for e, pour, contre in ((d, a, c), (x, c, a)):
                    gagne = pour > contre
                    b[e][0] += 2 if gagne else 1
                    b[e][1 if gagne else 2] += 1
                    b[e][3] += pour - contre
        return b
    total = bilan(codes)
    ordre = []
    for _, groupe in itertools.groupby(sorted(codes, key=lambda e: -total[e][0]), key=lambda e: total[e][0]):
        groupe = list(groupe)
        entre = bilan(groupe)
        ordre += sorted(groupe, key=lambda e: (-entre[e][0], -entre[e][3], -total[e][3]))
    return ordre, total


def calendrier(texte, champ):
    """{(domicile, extérieur): date} lu dans la partie « Calendrier », si l'article en a une."""
    m = re.search(r'=== Calendrier ===(.*?)\n===? ?[^=]', texte, re.S)
    if not m:
        return {}
    page_code = {}
    entete = re.search(r'\{\{Basket résultat début.*', texte).group(0)
    for page, code in re.findall(r'\[\[([^]|]+)\|([^]]+)\]\]', entete):
        page_code[page.strip().lower()] = code.strip()
    dates = {}
    for journee in re.split(r'\{\{Boîte déroulante/début', m.group(1))[1:]:
        aller = retour = None
        for ligne in journee.splitlines():
            if not re.search(r'\]\]\s*(\{\{[^}]*\}\}\s*)*–\s*\[\[', ligne):
                continue
            avant, apres = re.split(r'\]\]\s*(?:\{\{[^}]*\}\}\s*)*–\s*\[\[', ligne, maxsplit=1)
            d1, d2 = (re.search(r'\{\{date\|(\d+)\D*?\|([a-zéû]+)\|(\d{4})', x) for x in (avant, apres))
            iso = [f'{d[3]}-{MOIS[d[2]]:02d}-{int(d[1]):02d}' if d else None for d in (d1, d2)]
            aller, retour = iso[0] or aller, iso[1] or retour
            dom, ext = page_code.get(cible(avant + ']]')), page_code.get(cible('[[' + apres))
            if not dom or not ext:
                sys.exit(f"{champ['code']} : match illisible dans le calendrier : {ligne[:160]}")
            dates[dom, ext], dates[ext, dom] = aller, retour
    return dates


def championnat(champ):
    texte = lire_page(champ['page'])
    scores, maj = resultats(texte, champ)
    codes = list(champ['equipes'])
    ordre, total = classement(codes, scores)
    nom = {c: champ['equipes'][c][0] for c in codes}
    dates = calendrier(texte, champ)
    if dates and len(dates) != len(codes) * (len(codes) - 1):
        sys.exit(f"{champ['code']} : calendrier incomplet ({len(dates)} matchs)")
    matchs = [[f'{d}-{x}', dates[d, x], '', nom[d], nom[x], ''] + [str(n) for n in scores.get((d, x), ('', ''))]
              for d, x in sorted(dates, key=lambda k: (dates[k], k))]
    return {'code': champ['code'], 'maj': maj, 'source': lien(champ['page']),
            'rows': [[i, nom[c], total[c][0], total[c][1] + total[c][2], total[c][1], total[c][2],
                      champ['equipes'][c][1]] for i, c in enumerate(ordre, 1)],
            'matchs': matchs}


def releves(connus):
    sortie = {}
    for ligne in csv.DictReader(open(RELEVES, encoding='utf-8'), delimiter=';'):
        cid, codes = ligne['id'], ligne['niveaux'].split()
        faux = [c for c in codes if c not in SENIORS and not JEUNES.match(c)]
        if cid not in connus or cid in sortie or faux or not codes or not ligne['source'].startswith('https://'):
            sys.exit(f'{RELEVES} : ligne à corriger : {cid} {faux}')
        sortie[cid] = {'n': codes, 'src': ligne['source']}
        if ligne['confirme'] == 'oui':
            sortie[cid]['ok'] = 1
    return sortie


def publies():
    s = open(SORTIE, encoding='utf-8').read()
    return json.loads(s[s.index('{'):s.rindex('}') + 1])['championnats']


def main(args):
    connus = {c['id'] for c in seo.load('data/clubs.js', 'BS_CLUBS')}
    niveaux = releves(connus)
    champs = publies() if '--sans-reseau' in args else [championnat(c) for c in CHAMPIONNATS]
    for ch in champs:
        for ligne in ch['rows']:
            cid = ligne[6]
            if cid is None:
                continue
            if cid not in connus:
                sys.exit(f"{ch['code']} : club inconnu {cid}")
            fiche = niveaux.setdefault(cid, {'n': [], 'src': ch['source'], 'ok': 1})
            if ch['code'] not in fiche['n']:
                fiche['n'].insert(0, ch['code'])
        print(ch['code'], 'au', ch['maj'], ':', ', '.join(f'{r[0]} {r[1]} {r[2]}' for r in ch['rows']))
    donnees = {'saison': SAISON, 'maj': datetime.date.today().isoformat(), 'clubs': niveaux, 'championnats': champs}
    with open(SORTIE, 'w', encoding='utf-8') as f:
        f.write('/* Fabriqué par tools/niveaux.py. Résultats LFB et LF2 : Wikipédia, CC BY-SA 4.0. */\nwindow.BS_NIVEAUX = '
                + json.dumps(donnees, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(len(niveaux), 'clubs avec un niveau ; VERSION', outil_clubs.nouvelle_version())


if __name__ == '__main__':
    main(sys.argv[1:])
