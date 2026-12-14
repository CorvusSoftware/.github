# CLAUDE.md — Site CorvusSoftware

Site vitrine officiel de l'organisation open source **CorvusSoftware**, publié par GitHub Pages
depuis `main:/docs` à l'adresse `https://corvussoftware.github.io/.github/`.
Ce fichier fixe l'architecture, la charte graphique et les conventions bilingues. Il complète
`site/README.md` (procédures de maintenance) ; en cas de conflit, ce fichier fait foi pour le design.

## 1. Architecture (à préserver)

```
site/                 SOURCES — on édite ici
  site.json           manifeste : pages, routes FR/EN, titres, descriptions, libellés UI
  pages/{fr,en}/      contenu <main> seul, un fichier par page et par langue
  templates/          page.html, header.html, footer.html, 404.html, share-card.html…
  projects.json       pôles et projets (source unique du menu « Projets », du pied de page et des fiches)
  project-versions.json cache des versions (dernière release ou version déclarée), écrit par
                      scripts/update_project_versions.py, jamais par le build
  *.json              autres données : releases, download, cards, project-licenses
scripts/build_site.py générateur (Python 3.12, bibliothèque standard uniquement)
docs/                 SORTIE publiée — HTML généré, ne jamais éditer à la main
  assets/             CSS, JS, SVG, images, polices : écrits à la main, versionnés
tests/                tests Python + Playwright (Chromium)
.github/workflows/    site-checks, github-links, retro-release-check, project-versions (rafraîchissement hebdomadaire
                      avec commit sur main ; contrôle en lecture seule sur push)
```

Règles :
- **Jamais** d'édition directe de `docs/**/*.html` ni de `docs/sitemap.xml`. Le site ne publie pas de flux RSS
  (retiré à la demande du mainteneur) ; `check_site.py` refuse qu’il réapparaisse.
- Toute modification de source s'accompagne de la régénération, dans le même commit :
  ```sh
  python3 scripts/build_site.py
  python3 scripts/build_site.py --check
  python3 scripts/check_site.py
  python3 tests/test_release_monitor.py && python3 tests/test_github_links.py
  python3 tests/test_mobile_menu.py   # Playwright, Chromium
  ```
- Le build reste **sans dépendance tierce** (stdlib). Les données distantes éventuelles
  (statut des dépôts) sont récupérées au build, mises en cache dans `site/*.json` et versionnées :
  le site publié ne fait **aucun appel réseau** vers des API au chargement.
- Aucun CDN, tracker, police ou script tiers. Tout asset est auto-hébergé dans `docs/assets/`.
- Nouveau type de page → nouveau `layout` déclaré dans `DESKTOP` de `build_site.py` et dans `site.json`.
- Conserver les identifiants d'ancre publics (`faq-no-core`, `faq-game-missing`, `faq-save-state`,
  `projects`, `ecosystem`, `contribute`) et les `id` de `releases.json`.

## 2. Conventions bilingues FR / EN

- Français = langue par défaut, à la racine. Anglais sous `en/`.
- Les **slugs sont traduits** (`demarrer/` ↔ `en/get-started/`) et déclarés uniquement dans `site.json`.
  Les noms de projet ne se traduisent pas (`corvuscore/` ↔ `en/corvuscore/`).
- Chaque page existe **dans les deux langues, avec la même structure** (mêmes sections, mêmes `id`,
  même ordre). Une page sans traduction ne doit pas être publiée.
- Tout libellé d'interface (navigation, boutons, aria-label, alt) vit dans `site.json > locales`,
  jamais en dur dans un template.
- Typographie française : espace insécable avant `: ; ! ? »` et après `«`, apostrophe typographique `’`,
  points de suspension `…`. Anglais : guillemets “ ” et apostrophe `’`.
- `lang` correct sur `<html>` et sur tout fragment dans l'autre langue ; `hreflang` + `x-default` générés.
- Le sélecteur de langue pointe vers la **page équivalente**, pas vers l'accueil.

## 3. Charte graphique — « Observatoire »

Esprit : un observatoire de nuit. Le grand corbeau et la lune ; calme, précis, technique.
Un seul accent lumineux (la lune). Pas de dégradés criards, pas de néon, pas de glassmorphism
(seul l’en-tête collant utilise un léger flou d’arrière-plan).

### Couleurs (tokens CSS dans `:root`, aucune couleur en dur ailleurs)

| Token           | Valeur     | Usage                                         |
|-----------------|------------|-----------------------------------------------|
| `--ink`         | `#06080f`  | fond le plus profond (pied de page, ciel)     |
| `--night`       | `#0a0e18`  | fond principal                                |
| `--surface`     | `#10172a`  | cartes, panneaux                              |
| `--surface-2`   | `#162038`  | survol, éléments surélevés                    |
| `--line`        | `#24304a`  | bordures, séparateurs                         |
| `--line-strong` | `#34436a`  | bordures de boutons, éléments actifs          |
| `--text`        | `#eef2f8`  | texte principal                               |
| `--muted`       | `#9aa8c0`  | texte secondaire (≥ 6.7:1 sur toutes surfaces)|
| `--faint`       | `#8190aa`  | métadonnées, licences (≥ 5:1 sur surface-2)   |
| `--moon`        | `#dfe7f3`  | **accent unique** : CTA, liens actifs, focus  |
| `--moon-warm`   | `#f2e6c8`  | halo lunaire, rares mises en valeur           |

Teintes de pôle — **uniquement** pour de petits marqueurs (puce, filet, icône), jamais en aplat :
`--pole-emu: #8fb8ff` (émulation) · `--pole-ai: #b9a6ff` (IA) · `--pole-sec: #7fd6c2` (sécurité).

Contraste WCAG AA minimum pour tout texte ; focus visible `outline: 3px solid var(--moon)` + offset 3 px
(valeur vérifiée par `tests/test_mobile_menu.py`).

### Typographie (auto-hébergée, `woff2`, `font-display: swap`, sous-ensemble latin)

- **Titres et texte :** Geist (sans-serif technique), fonte variable 400–700 dans `docs/assets/fonts/`
  (licence OFL dans `OFL.txt`, sous-ensemble latin généré avec fontTools). Titres ≈ 620–640.
- **Code, surtitres, métadonnées, numéros :** Geist Mono. Surtitres en capitales, `letter-spacing: .08em`.
- Échelle fluide via `clamp()` : `--step--1` … `--step-5` (ratio ≈ 1.25). H1 accueil ≤ `--step-5`.
- Mesure de lecture 60–72 caractères ; `text-wrap: balance` sur les titres, `pretty` sur les paragraphes.

### Mise en page

- Conteneur `--frame: 72rem`, gouttières `clamp(1rem, 4vw, 2rem)`.
- Espacements via tokens `--space-1` … `--space-8` (base 0.25 rem ×2).
- **Breakpoints unifiés** (mobile first, `min-width`) : `40rem`, `64rem`, `80rem`. Rien d'autre.
- Rayons : `--radius-s: .375rem`, `--radius-m: .75rem`, `--radius-l: 1.25rem`.
- Hiérarchie : une seule idée par section, un seul CTA primaire par écran.

### Motifs graphiques

- Emblème : l’illustration `docs/assets/raven-night.jpg` (+ variantes WebP 480/800/1200, ratio 4:3) sur l’accueil,
  la 404 et les cartes de partage. Logo : tête de corbeau vectorisée dans `corvus-mark.svg` (tuile aux coins arrondis
  `--surface-2` + filet `--line-strong`, tracé `--text`), utilisé pour le favicon, l’en-tête, le pied de page et les cartes ;
  `apple-touch-icon.png` (180 px, fond plein, iOS arrondit lui-même). Jamais déformés, jamais recolorés hors palette.
- Ciel étoilé : SVG/CSS léger, statique par défaut ; scintillement/orbites animés **uniquement** sous
  `prefers-reduced-motion: no-preference`.
- Icônes : SVG inline, trait 1.5 px, `currentColor`, `aria-hidden="true"`.

## 4. Front-end

- HTML sémantique, une seule `<h1>` par page, landmarks (`header`, `nav`, `main#main`, `footer`).
- CSS : un point d'entrée `site.css` organisé en couches `@layer reset, tokens, base, layout, components, pages, utilities;`.
  Les fichiers spécialisés (`resources.css`, `navigation.css`) restent possibles mais consomment les tokens.
- Menus : `<details data-menu>` (menu « Projets » bureau, menu mobile). `menu.js` ne fait que les refermer
  (choix, Échap, clic extérieur, un seul ouvert) ; aucun lien ne doit dépendre du script.
- JavaScript : **amélioration progressive** seulement. Le site doit être entièrement utilisable sans JS
  (menu en `<details>`, FAQ en `<details>`). Scripts en `defer`, modules ES, aucun framework.
- Images : `width`/`height` explicites, `loading="lazy"` hors premier écran, WebP + repli JPEG, `alt` traduit.
- Budget : < 100 Ko de CSS+JS+polices transférés sur l'accueil (hors images).
- Responsive vérifié à 360, 768, 1280 et 1600 px de large.

## 5. Contenu et projets

Trois pôles, chaque projet a sa fiche dédiée dans les deux langues :
- **Émulation modulaire :** CorvusRetro (Android, guide existant), CorvusCore (C++20), CorvusAPI (C),
  CorvusRepository (distribution des cœurs).
- **IA locale et recherche :** CorvusLLM (modèles GGUF), CorvusAI / CorvusBrain (recherche ; CorvusCode est un projet futur).
- **Sécurité Discord :** cDefensor.

Une fiche projet (layout `project`, `site/pages/{fr,en}/<clé>.html`) suit toujours le même gabarit : en-tête (pôle, nom, accroche, statut, licence, lien dépôt),
« À quoi ça sert », « Comment ça s'articule » (liens vers les projets voisins), « Démarrer », « Contribuer ».
Sections aux `id` fixes `usage`, `architecture`, `start`, `contribute` ; marqueurs de build `{{license:Nom}}`,
`{{pole_nav:Nom}}` (projets voisins générés depuis `projects.json`), `{{version:Nom}}` (un `<li>` de `.project-facts` :
dernière release publique, sinon version déclarée « non publiée », sinon rien) et `{{arrow}}` (icône de lien externe).
Chaque fiche a sa carte de partage (`site/cards.json`, accent = teinte du pôle, `scripts/render_share_cards.py`).
Composants : `.project-hero`, `.project-facts`, `.engine-list`, `.key-points`, `.stack-diagram` (couche courante
`.is-current`), `.relation-grid`, `.code-block`, `.project-caveat`, `.project-note`. Un état d’avancement daté
(projets sans version publiée : CorvusLLM, cDefensor) se place dans `#usage` : `h3.project-subtitle` +
`dl.engine-list.status-list` (Testé / À valider / Prévu) et une date `<time>` dans `.project-facts`. La classe de pôle
(`emulation`, `ai`, `security`) sur `<main>` fixe `--accent`.
Ne jamais inventer de version, de statistique ou de fonctionnalité : la source de vérité est le dépôt GitHub.
Un lien vers une documentation uniquement en français est signalé « (French) » dans la version anglaise.
Accueil (4 sections) : `.raven-home` (corbeau + 3 projets en vedette), `#projects` (trois `.pole` avec cartes
`.card` entièrement cliquables vers les fiches), `#ecosystem` (schéma + aperçu CorvusRetro), `#contribute`
(`{{latest_news}}` généré depuis `releases.json` + 3 tuiles). Un pseudo-élément décoratif dans un titre utilise
`content: "…" / ""` pour ne pas modifier son nom accessible.
Rappel légal permanent : aucune ROM, BIOS ou jeu commercial fourni ; pas d'affiliation à Nintendo.

## 6. Git

- Travail directement sur `main` (demande du mainteneur). Commits atomiques, messages en français,
  format `type: description` (`feat`, `fix`, `style`, `docs`, `refactor`, `test`, `chore`).
- Sources et fichiers générés dans le même commit ; la CI **Site checks** doit rester verte.
