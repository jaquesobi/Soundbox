# SoundBox

Des sons par-dessus la musique, déclenchables par tout le monde.

- **Sons** : uniquement ceux du dossier `sons/` et ceux importés depuis le téléphone.
- **Hôte** : le téléphone Android connecté à l'enceinte, avec l'app (APK). Il joue les sons, même écran éteint ou avec une autre app affichée.
- **Invités** : une page web, ouverte par QR code ou lien, sans installation. Leurs appuis sont relayés à l'hôte par internet.

## Ajouter des sons à la bibliothèque

Déposer des fichiers audio dans le dossier [`sons/`](sons) (sur github.com : *Add file → Upload files*).
Chaque fichier devient un pad. Le nom du fichier donne le nom du pad ; un préfixe numérique
(`01_`, `02_`…) fixe l'ordre sans s'afficher.

À chaque modification du dépôt, GitHub reconstruit l'app (onglet *Actions*, environ 3 minutes)
et publie le nouvel APK dans *Releases → latest*. L'installer par-dessus l'ancien conserve
les sons importés depuis le téléphone.

Les sons peuvent aussi être ajoutés depuis l'app (« + Sons ») : ils restent alors sur ce téléphone.

## Organisation

| Dossier | Contenu |
| --- | --- |
| `web/` | l'app (une page HTML) |
| `sons/` | la bibliothèque de sons partagée |
| `scripts/build.mjs` | assemble `dist/` (page + sons), embarqué dans l'APK et publié pour les invités |
| `android/` | la coque Android (page embarquée + service d'arrière-plan) |
| `test/` | test de bout en bout (hôte + télécommande dans Chrome, relais local) |

Test local : `npm ci && npm run build`, puis dans `test/` : `npm i`, `node server.js &`, `python3 run.py /tmp`.
