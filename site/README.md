# Maintenir le site CorvusSoftware

Le site de production reste hébergé par GitHub Pages depuis `main:/docs`.
Aucun générateur ni JavaScript tiers n'est exécuté pour servir les pages.

## Modifier le site

- **Textes des pages :** `site/pages/fr/` et `site/pages/en/`. Chaque fichier contient uniquement le bloc principal `<main>`.
- **Routes, titres, descriptions et libellés bilingues :** `site/site.json`. Chaque page possède une version française et une version anglaise.
- **En-tête, navigation, pied de page et structure :** `site/templates/`.
- **Pôles et projets :** `site/projects.json` alimente le menu « Projets », le menu mobile et le pied de page. `page` désigne la clé d’une page de `site.json`, ou `null` pour renvoyer vers le dépôt GitHub en attendant une fiche.
- **Fiches projets :** layout `project` (CorvusCore, CorvusAPI, CorvusRepository, CorvusAI). Le gabarit et ses marqueurs (`{{license:…}}`, `{{pole_nav:…}}`, `{{arrow}}`) sont décrits dans `CLAUDE.md` § 5. Leur contenu vient des README publics des dépôts : le mettre à jour quand une version ou un statut change.
- **Page d’erreur bilingue :** `site/templates/404.html` génère `docs/404.html`. Elle reste hors du plan du site et ses liens partent de la racine du site, même sur une URL introuvable profonde.
- **Images, styles et script du menu :** `docs/assets/`. Ces fichiers restent écrits à la main.
- **Polices :** Geist et Geist Mono (OFL) dans `docs/assets/fonts/`, réduites au latin. Pour les régénérer depuis le paquet npm `geist` :
  `fonttools varLib.instancer Geist-Variable.ttf wght=400:700 -o tmp.ttf`, puis
  `pyftsubset tmp.ttf --unicodes="U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2190-2199,U+2212,U+2215,U+FEFF,U+FFFD" --layout-features='kern,liga,calt,tnum,ss01,zero,case' --flavor=woff2`.
- **Charte graphique et conventions :** voir `CLAUDE.md` à la racine.

Ne pas éditer directement les fichiers HTML générés dans `docs/`. Après une modification, régénérer les pages et le plan du site, puis inclure les sources et les fichiers générés dans le même commit :

```sh
python3 scripts/build_site.py
python3 scripts/build_site.py --check
python3 scripts/check_site.py
```

La génération n'a besoin que de Python 3.12 et de sa bibliothèque standard. Le plan du site public est disponible à
`https://corvussoftware.github.io/.github/sitemap.xml`. Les URL canoniques et les paires français/anglais sont générées depuis le même manifeste.

## Mettre à jour le téléchargement CorvusRetro

Vérifier la version, le statut de préversion, le fichier APK joint et les notes sur
[les versions officielles de CorvusRetro](https://github.com/CorvusSoftware/CorvusRetro/releases).
Modifier `site/download.json`, puis régénérer le site. Les deux guides reprennent la même version et le même fichier.
L’accueil pointe vers cet encadré dans la langue du visiteur.

## Versions des projets

Les fiches affichent la dernière release publique de chaque dépôt (préversions comprises) ou, à défaut,
la version écrite dans ses sources (`declared_version` dans `site/projects.json`, par exemple
`project(CorvusCore VERSION …)`). Le build lit uniquement le cache versionné `site/project-versions.json` :

```sh
python3 scripts/update_project_versions.py   # interroge GitHub et réécrit le cache
python3 scripts/build_site.py
```

Le workflow **Project versions** rafraîchit ce cache chaque lundi (et à la demande depuis l’onglet Actions) :
il régénère le site, relance `build_site.py --check`, `check_site.py` et les tests de versions, puis, seulement
s’il y a un changement, commit `chore: mettre à jour les versions des projets` sur `main` et demande une
publication GitHub Pages. Sur un push qui touche ces fichiers, il se contente de comparer le cache avec GitHub,
sans écrire. `GITHUB_TOKEN` est utilisé s’il est défini.

## Journal et flux RSS

Les sorties publiques sont décrites une seule fois dans `site/releases.json` : date réelle de publication UTC,
lien officiel, titres et résumés dans les deux langues. Le journal et les flux `docs/rss.xml` (FR) et
`docs/en/rss.xml` (EN) sont régénérés ensemble. Garder l’identifiant `id` stable pour qu’un lecteur
RSS ne présente pas une correction comme une nouvelle publication. Les jalons sans release restent dans le journal.

## Contrôle du téléchargement Android

Le workflow **CorvusRetro release check** vérifie chaque matin et à la demande que l’APK sélectionné
est toujours publié. Une nouvelle release Android (préversion comprise) crée un avertissement dans le
résumé du contrôle ; un APK manquant fait échouer le contrôle. Aucun fichier ni version affichée
n’est modifié automatiquement. GitHub peut désactiver les déclenchements planifiés après 60 jours
sans activité sur un dépôt public ; relancer ou réactiver le workflow depuis l’onglet Actions si besoin.

## Cartes de partage des projets

L’illustration principale du grand corbeau est une image générée, sans texte incrusté.
L’accueil utilise ses variantes WebP (480, 800 et 1 200 px) et garde
`docs/assets/raven-night.jpg` comme repli. La 404 et les cartes de partage réutilisent
la même illustration. En cas de remplacement, conserver le ratio 4:3 ou mettre à jour
les dimensions indiquées dans le HTML.

Modifier `site/cards.json` pour les libellés, les couleurs (teinte du pôle) et les noms de fichier ; chaque page
de projet doit avoir sa carte (vérifié par les tests). Le libellé de pôle vient de `site/projects.json`. Pour régénérer
les JPEG de partage (1200 × 630), lancer `python3 scripts/render_share_cards.py` après avoir installé
les dépendances Chromium indiquées ci-dessous. Inclure les JPEG générés dans le commit.
Le site publié ne charge pas Chromium ni d’outil tiers pour les afficher.

## Mini-visite CorvusRetro

Les repères numérotés sont superposés à la capture dans les guides FR et EN
(positions et styles dans `docs/assets/resources.css`). Les légendes restent lisibles sans JavaScript.
Les pages d’accueil et les guides chargent une variante WebP adaptée à la densité de l’écran ;
le JPEG original reste le repli. À chaque changement de capture, vérifier les trois repères et
régénérer les variantes, par exemple avec ImageMagick :

```sh
for width in 480 768; do
  magick docs/assets/corvusretro-android.jpg -strip -resize "${width}x" -define webp:method=6 -quality 87 "docs/assets/corvusretro-android-${width}.webp"
done
```

## Liens publics GitHub

Le workflow **CorvusSoftware GitHub links** contrôle les liens publics vers l’organisation
(articles de documentation, dépôts, versions et pages GitHub), chaque lundi, à la demande
et après une mise à jour des sources. Un lien n’est signalé comme cassé que si deux requêtes
confirment une absence HTTP 404 ou 410. Les pannes et limitations sont indiquées séparément.
Les APK, déjà vérifiés par un autre workflow, ne sont pas téléchargés.

## Signalement CorvusRetro

Les textes statiques dans `site/feedback/` préremplissent le brouillon GitHub
depuis le guide et la page de contribution, dans la langue du visiteur. Le site
ne stocke ni n’envoie le contenu d’un signalement ; le visiteur le remplit et
le publie lui-même sur GitHub si nécessaire. Les liens vers les tickets déjà ouverts
restent disponibles.

## Licences, documentation et liens vers la FAQ

La liste `site/project-licenses.json` est partagée par les deux accueils et les fiches
des projets qui ont une page dédiée. Les valeurs correspondent aux fichiers publics
des dépôts GitHub ; `null` signifie qu’aucune licence n’est indiquée et n’ajoute aucun lien.

Dans `site/download.json`, ne renseigner `docs_tag` qu’après avoir vérifié que `docs/navigation.md`
et `docs/individual-cores.md` existent au même tag que l’APK. Sans cette information, le guide
identifie les liens vers la branche principale comme de la documentation de développement.

Un lien direct de FAQ pointe vers le bloc de réponse à l’intérieur de `<details>`, et non vers
la question : le navigateur ouvre la réponse en suivant le fragment, sans script.
Conserver les identifiants `faq-no-core`, `faq-game-missing` et `faq-save-state` dans les deux langues.

## Vérifications automatiques

Le workflow **Site checks** vérifie que les pages générées sont à jour, les liens internes et les ancres existent, et le plan du site correspond exactement aux pages traduites. Il teste aussi la navigation tactile et clavier, le raccourci vers le contenu, le téléchargement et la page 404 dans Chromium, en local. Il ne modifie pas les paramètres de publication GitHub Pages et ne vérifie pas la disponibilité permanente des sites externes.

Pour exécuter le test navigateur localement dans un environnement Python isolé :

```sh
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/test_mobile_menu.py
```
