# BasketSpot

Clubs de basket, playgrounds et terrains 3x3 partout en France, sur une carte.

Site : https://basketspot.fr

## Données
- Terrains : Recensement des équipements sportifs (Data ES, ministère des Sports), Licence Ouverte 2.0.
- Clubs : Répertoire SIRENE (INSEE), associations dont le nom contient « basket ». Liste non officielle, placée au centre de la commune. 33 clubs absents (id « wp-… ») ajoutés à la main d'après Wikipédia. Paris : liste contrôlée le 22/12/2026, clubs placés sur leur salle (« exact », « gyms »), 17 clubs ajoutés (id « vp-… ») d'après les créneaux publiés par la Ville de Paris. Banlieue (77, 78, 91 à 95) : 128 clubs ajoutés (id « vb-… ») d'après les listes publiques des comités de basket, salles placées avec Data ES et l'IGN.

## Contenu
- `index.html` : l'application (carte Leaflet, PWA).
- `data/` : terrains et clubs.
- `sw.js`, `manifest.webmanifest` : fonctionnement hors ligne et installation.
