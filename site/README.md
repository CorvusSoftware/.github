# Maintenir le site CorvusSoftware

Le site de production reste hébergé par GitHub Pages depuis `main:/docs`.
Aucun générateur ni JavaScript tiers n'est exécuté pour servir les pages.

## Modifier le site

- **Textes des pages :** `site/pages/fr/` et `site/pages/en/`. Chaque fichier contient uniquement le bloc principal `<main>`.
- **Routes, titres, descriptions et libellés bilingues :** `site/site.json`. Chaque page possède une version française et une version anglaise.
- **En-tête, navigation, pied de page et structure :** `site/templates/`.
- **Images, styles et script du menu :** `docs/assets/`. Ces fichiers restent écrits à la main.

Ne pas éditer directement les fichiers HTML générés dans `docs/`. Après une modification, régénérer les pages et le plan du site, puis inclure les sources et les fichiers générés dans le même commit :

```sh
python3 scripts/build_site.py
python3 scripts/build_site.py --check
python3 scripts/check_site.py
```

La génération n'a besoin que de Python 3.12 et de sa bibliothèque standard. Le plan du site public est disponible à
`https://corvussoftware.github.io/.github/sitemap.xml`. Les URL canoniques et les paires français/anglais sont générées depuis le même manifeste.

## Vérifications automatiques

Le workflow **Site checks** vérifie que les pages générées sont à jour, les liens internes et les ancres existent, et le plan du site correspond exactement aux pages traduites. Il teste aussi la navigation tactile et clavier dans Chromium, en local. Il ne modifie pas les paramètres de publication GitHub Pages et ne vérifie pas la disponibilité permanente des sites externes.

Pour exécuter le test navigateur localement dans un environnement Python isolé :

```sh
python -m pip install -r tests/requirements.txt
python -m playwright install chromium
python tests/test_mobile_menu.py
```
