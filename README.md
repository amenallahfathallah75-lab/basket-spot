# BasketSpot

Clubs de basket, playgrounds et terrains 3x3 partout en France, sur une carte.

Site : https://basketspot.fr

## Données
- Terrains : Recensement des équipements sportifs (Data ES, ministère des Sports), Licence Ouverte 2.0.
- Clubs : Répertoire SIRENE (INSEE), associations dont le nom contient « basket ». Liste non officielle, placée au centre de la commune. 33 clubs absents (id « wp-… ») ajoutés à la main d'après Wikipédia. Paris : liste contrôlée le 22/12/2026, clubs placés sur leur salle (« exact », « gyms »), 17 clubs ajoutés (id « vp-… ») d'après les créneaux publiés par la Ville de Paris. Banlieue (77, 78, 91 à 95) : 128 clubs ajoutés (id « vb-… ») d'après les listes publiques des comités de basket, salles placées avec Data ES et l'IGN. Auvergne-Rhône-Alpes (contrôle du 23/12/2026) : 81 clubs ajoutés (id « va-… ») d'après les listes publiques des comités de basket, l'Office des sports de Lyon et les sites des clubs et des villes ; les anciens liens des doublons retirés sont redirigés. Autres régions (contrôle du 23/12/2026, 21 départements) : 191 clubs ajoutés, dont ceux en id « vr-… » d'après les listes publiques des comités 10, 21, 27, 29, 31, 37, 47, 49, 52, 56, 68, 71, 72 et 85 ; dans les dép. 02, 06, 59, 60, 62, 67 et 80, les listes des comités sont réservées : les clubs ajoutés et les salles viennent de SIRENE et de Data ES. Autres départements (2e contrôle du 23/12/2026) : 27 clubs ajoutés (id « vs-… ») d'après les sites des clubs, des villes et des comités 23, 36, 45 et 58, 314 clubs placés, dont 172 d'après leur siège déclaré dans SIRENE (à confirmer).

## Contenu
- `index.html` : l'application (carte Leaflet, PWA).
- `data/` : terrains et clubs.
- `sw.js`, `manifest.webmanifest` : fonctionnement hors ligne et installation.
