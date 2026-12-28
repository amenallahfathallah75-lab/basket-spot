# BasketSpot : guide pour Claude

Site statique (GitHub Pages, branche `main` = en ligne sur basketspot.fr) + base Supabase « Basket Spot ». Répondre en français simple.

## Ne jamais lire en entier
- `index.html` : 7 250 lignes, 490 Ko. Trouver la section, puis lire 50 à 100 lignes autour :
  `grep -n '=====' index.html | cut -c1-110`
- `data/clubs.js` (870 Ko) et `data/terrains.js` (1,9 Mo) : tout tient sur une ligne. Toujours couper les sorties (`cut -c1-200`) et passer par `tools/clubs.py`.
- `basket/` : environ 1 700 pages générées par `tools/build_seo.py`. Ne pas les modifier ni les afficher ; pour un diff, `git diff --stat | tail -1` ou `git diff -- . ':!basket'`.
- `vendor/` : bibliothèques, ne pas toucher.

## Outils
- `python3 tools/clubs.py cherche <texte>`, `fiche <id>`, `bilan [dep]`, `controle`
- `python3 tools/clubs.py prepare` après tout changement de clubs ou de terrains : contrôle, pages Google, `VERSION` de `sw.js`.
- `python3 tools/niveaux.py` : refait `data/niveaux.js` (niveaux de `tools/niveaux.csv`, classements LFB et LF2 calculés depuis Wikipédia). `--sans-reseau` garde les classements.
- Changement de `index.html`, logos ou fichiers de `vendor/` sans toucher aux données : augmenter seulement `VERSION` dans `sw.js`.

## Où se trouve quoi
- Styles : début de `index.html` (avant la ligne `/* ===================== STOCKAGE`). Tout le code de l'appli est ensuite, par sections `=====`.
- Clubs : `{id, name, dep, city, postcode, lat, lon, sigle, exact?, gyms?, src?}`. `exact` = placé sur son gymnase, sinon centre de la commune. Identifiants : SIREN, ou `wp- vp- vb- va- vr- vs-` pour les ajouts. Ne pas changer un id : des liens `?club=<id>` ont été envoyés par e-mail.
- Logo d'un club : `logos/<id>.webp` + son id dans `CLUB_LOGOS` (`index.html`).
- Photos libres des terrains : `data/photos.js` (auteur, licence, lien, affichés sur la photo) + `photos/terrains/<equip_numero>.webp` (1200x750) et `-mini.webp` (112x112, épingle). Sources : Panoramax, Wikimedia Commons. Regarder chaque photo avant de l'ajouter.
- Fiche complétée par un club : demande dans `club_claims` (infos jointes dans `proposal`), publiée dans `club_details` à la validation ; `applyClubDetail` la pose par-dessus `data/clubs.js`. Changements de base : `tools/sql/`.
- Modération : table `admins` (`owner` = administrateur, sinon modérateur), nommés dans Profil → Inscrits (`admin_members`, `set_moderator`). Messages avec l'auteur d'un terrain : `spot_messages`. Notifications : fonction Supabase `tools/supabase/alertes`, appelée par `notify_admin_new` (clés dans `app_secrets`, jamais dans le dépôt).
- Page d'un gymnase : `openGymPage` (clubs rapprochés par nom de salle et commune). Basket fauteuil : `clubFauteuil`, reconnu au nom du club ; exceptions dans `FAUTEUIL_SAUF`. Section loisir : `club_details.loisir`.
- Tableau de bord (administrateur) : `openDashboard`, fonction SQL `admin_dashboard`. Une nouvelle action comptée par `trackEvent` doit aussi être ajoutée à la liste de `track_event` (SQL).
- Version anglaise : `data/en.js`, chargé seulement si `LANG` vaut `en` (choix dans Profil, sinon langue du téléphone ; les robots restent en français). Tout texte français ajouté ou modifié dans l'appli doit y avoir sa traduction, sinon il s'affiche en français.
- Niveaux, filtres, classements : codes dans `LEVELS` (`index.html`), repris par `tools/niveaux.py` et `club_teams_ok` (SQL). Aucune donnée de la FFBB n'est chargée : ses conditions interdisent toute reprise sans accord écrit.

## Règles
- Données publiques réutilisables seulement ; pas le serveur de la FFBB ni une liste « reproduction interdite ». Dire ce qui n'est pas vérifié.
- Logo et couleurs inchangés (rouge #D2432F, ballon blanc à traits foncés).
- Une modification passe par une PR ; fusionner = mettre en ligne, seulement avec l'accord du propriétaire.
- Vérifier dans Chromium (`python3 -m http.server`), au format téléphone.
