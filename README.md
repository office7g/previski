# PreviSki 3 Vallées

Où skier dans les 3 Vallées, par grande zone, heure par heure.

`actualiser.py` recalcule les données et GitHub Pages les met en ligne toutes les 10 minutes en journée.

Mise en route : dépôt public, Settings > Pages > Source « GitHub Actions », secret `OPENROUTER_API_KEY` dans Settings > Secrets and variables > Actions.

Météo : MétéoSuisse ICON-CH1 et Météo-France AROME, et pour le soleil DWD ICON-D2, ItaliaMeteo ICON-2I et KNMI HARMONIE, via Open-Meteo. Pistes : © contributeurs OpenStreetMap via Overture Maps. Relief : Terrain Tiles (AWS). Projet personnel, sans lien avec les stations.

## Licence

Le code est sous licence [MIT](LICENSE). Elle ne couvre pas les données : les pistes viennent d'OpenStreetMap ([ODbL](https://opendatacommons.org/licenses/odbl/1-0/)), et la météo, les webcams, les ouvertures et les bulletins neige restent soumis aux conditions de leurs sources. `site/three.js` : three.js, licence MIT de ses auteurs.
