<div align="center">

  <a href="https://github.com/CorvusSoftware">
    <img src="https://github.com/CorvusSoftware.png" alt="Logo CorvusSoftware" width="112" height="112" />
  </a>

  <h1>CorvusSoftware</h1>

  <p><strong>Des logiciels ouverts, modulaires et indépendants.</strong></p>

  <p>Émulation rétro · Interopérabilité native · IA locale et recherche · Sécurité Discord</p>

  <p><sub>Open-source retro emulation, native interoperability, local-first AI, language-model research and Discord security.</sub></p>

  <p>
    <a href="https://corvussoftware.github.io/.github/">Site officiel</a> ·
    <a href="#pour-commencer">Pour commencer</a> ·
    <a href="#nos-projets">Nos projets</a> ·
    <a href="#contribuer">Contribuer</a>
  </p>

</div>

---

## Qui sommes-nous ?

CorvusSoftware développe des logiciels open source pour l’émulation de consoles classiques, l’intelligence artificielle et la sécurité des serveurs Discord. Les moteurs, les interfaces et les applications sont documentés et peuvent évoluer séparément.

## Pour commencer

- **Jouer sur Android :** [télécharger CorvusRetro](https://github.com/CorvusSoftware/CorvusRetro/releases), puis installer un cœur depuis l’application.
- **Intégrer un cœur :** suivre le [guide CorvusAPI](https://github.com/CorvusSoftware/CorvusAPI/blob/main/docs/GETTING-STARTED.md) pour relier un moteur à une application.
- **Explorer l’IA locale :** consulter la [documentation CorvusLLM](https://github.com/CorvusSoftware/CorvusLLM/blob/main/docs/README.md) et sa [feuille de route](https://github.com/CorvusSoftware/CorvusLLM/blob/main/docs/roadmap/ROADMAP.md).

## Nos projets

### Émulation et interopérabilité

| Projet | Rôle |
| :--- | :--- |
| **[CorvusRetro](https://github.com/CorvusSoftware/CorvusRetro)** | Application Android native en C11, avec bibliothèque de jeux, commandes tactiles et cœurs téléchargeables séparément. |
| **[CorvusCore](https://github.com/CorvusSoftware/CorvusCore)** | Moteurs d’émulation Game Boy, Game Boy Color et Game Boy Advance en C++20. La compatibilité GBA reste expérimentale. |
| **[CorvusAPI](https://github.com/CorvusSoftware/CorvusAPI)** | Interface binaire (ABI) en C permettant à une application de charger des cœurs natifs. L’ABI de base reste expérimentale. |
| **[CorvusRepository](https://github.com/CorvusSoftware/CorvusRepository)** | Catalogue et distribution des cœurs compatibles avec CorvusAPI, indépendamment de l’application Android. |

### IA locale et recherche

| Projet | Rôle |
| :--- | :--- |
| **[CorvusLLM](https://github.com/CorvusSoftware/CorvusLLM)** | Application d’IA personnelle en développement, conçue pour privilégier les modèles locaux GGUF et demander l’accord de l’utilisateur avant tout traitement distant. Le prototype de chat local a été testé sous Linux ; les versions mobiles restent à valider, et Companion et Work sont prévus. |
| **[CorvusAI](https://github.com/CorvusSoftware/CorvusAI)** | Recherche en Python et PyTorch sur l’entraînement de modèles de langage sans poids préentraînés. CorvusBrain est le socle expérimental ; CorvusCode reste un projet d’assistant de programmation. |

### Sécurité Discord

**[cDefensor](https://github.com/CorvusSoftware/cDefensor)** est un projet de bot de sécurité pour les serveurs Discord, axé sur la protection, l’audit et la récupération. Le projet est en développement et aucun service n’est proposé à ce stade.

## Notre écosystème

CorvusRetro charge les cœurs via CorvusAPI. CorvusCore fournit les moteurs officiels, distribués par CorvusRepository : un cœur compatible peut être mis à jour sans publier une nouvelle version de l’application Android. Côté IA, CorvusLLM développe l’application, tandis que CorvusAI étudie l’entraînement de modèles.

## Contribuer

Les retours, les signalements de bugs et les contributions sont les bienvenus. Consultez le guide du dépôt concerné avant d’ouvrir une issue ou une pull request.

- [Tous les dépôts publics](https://github.com/orgs/CorvusSoftware/repositories)
- [Contribuer à CorvusCore](https://github.com/CorvusSoftware/CorvusCore/blob/main/CONTRIBUTING.md)
- [Contribuer à CorvusAI](https://github.com/CorvusSoftware/CorvusAI/blob/main/CONTRIBUTING.md)

## Licences et transparence

Les licences varient selon le dépôt, notamment **AGPL-3.0-only** et **MIT**. Consultez le fichier `LICENSE` du projet avant de réutiliser son code.

**Émulation :** aucun jeu commercial, ROM ou BIOS protégé n’est fourni. CorvusSoftware n’est pas affilié à Nintendo.

---

<div align="center">
  <sub>Conçu et développé ouvertement par <a href="https://github.com/CorvusSoftware">CorvusSoftware</a>.</sub>
</div>
