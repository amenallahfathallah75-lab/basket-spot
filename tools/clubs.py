"""Consulter et préparer la publication de data/clubs.js sans ouvrir le fichier (870 Ko sur une ligne).
Usage :
  python3 tools/clubs.py cherche cholet      clubs dont le nom, la ville, le sigle ou l'id contient le texte (20 max)
  python3 tools/clubs.py fiche 441621885     fiche complète d'un club
  python3 tools/clubs.py bilan [dep]         nombre de clubs, placés sur leur gymnase ou au centre de la commune
  python3 tools/clubs.py controle            identifiants en double, champs vides, positions impossibles
  python3 tools/clubs.py prepare             contrôle, puis pages Google refaites et VERSION de sw.js augmentée
"""
import datetime, json, os, re, sys

sys.dont_write_bytecode = True
import build_seo as seo

ROOT = seo.ROOT


def texte(s):
    return seo.slug(str(s or '')).replace('-', ' ')


def controle(clubs):
    erreurs, vus = [], set()
    for c in clubs:
        if c['id'] in vus:
            erreurs.append(f"id en double : {c['id']}")
        vus.add(c['id'])
        for champ in ('id', 'name', 'dep', 'city', 'postcode'):
            if not c.get(champ):
                erreurs.append(f"{c['id']} : {champ} vide")
        if not (-90 <= c['lat'] <= 90 and -180 <= c['lon'] <= 180) or (c['lat'], c['lon']) == (0, 0):
            erreurs.append(f"{c['id']} : position impossible")
        if c.get('exact') and not c.get('gyms'):
            erreurs.append(f"{c['id']} : « exact » sans gymnase")
    return erreurs


def nouvelle_version():
    chemin = os.path.join(ROOT, 'sw.js')
    source = open(chemin, encoding='utf-8').read()
    ancienne = re.search(r"const VERSION = 'bs-([\d-]+)([a-z])'", source)
    jour = datetime.date.today().isoformat()
    lettre = 'a'
    if ancienne.group(1) == jour:
        if ancienne.group(2) == 'z':
            sys.exit('VERSION : lettre z déjà utilisée aujourd\'hui, à changer à la main dans sw.js')
        lettre = chr(ord(ancienne.group(2)) + 1)
    version = f'bs-{jour}{lettre}'
    source = source.replace(ancienne.group(0), f"const VERSION = '{version}'")
    open(chemin, 'w', encoding='utf-8').write(source)
    return version


def main(args):
    if not args:
        sys.exit(__doc__)
    commande, reste = args[0], ' '.join(args[1:])
    clubs = seo.load('data/clubs.js', 'BS_CLUBS')
    if commande == 'cherche' and reste:
        trouves = [c for c in clubs if texte(reste) in texte(' '.join((c['name'], c['city'], c['sigle'], c['id'])))]
        for c in trouves[:20]:
            print(c['id'], '|', c['name'], '|', c['postcode'], c['city'], '|', 'gymnase' if c.get('exact') else 'centre-ville')
        print(len(trouves), 'trouvé(s)')
    elif commande == 'fiche' and reste:
        print(json.dumps([c for c in clubs if c['id'] == reste], ensure_ascii=False, indent=1))
    elif commande == 'bilan':
        choix = [c for c in clubs if not reste or c['dep'] == reste.upper()]
        places = sum(1 for c in choix if c.get('exact'))
        print(len(choix), 'clubs,', places, 'sur leur gymnase,', len(choix) - places, 'au centre de la commune')
    elif commande in ('controle', 'prepare'):
        erreurs = controle(clubs)
        print('\n'.join(erreurs[:30]) or 'Contrôle : rien à signaler')
        if erreurs:
            sys.exit(f'{len(erreurs)} problème(s)')
        if commande == 'prepare':
            seo.build()
            print('VERSION', nouvelle_version())
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main(sys.argv[1:])
