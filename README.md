# ASSR Sentinel

Plateforme Python de supervision, d'analyse de journaux SSH et de gestion des incidents de sécurité.

**Projet de synthèse – Licence professionnelle ASSR**  
**Date de remise et de soutenance : 7 décembre 2026**

## Équipe et répartition des responsabilités

| Membre | Responsabilités principales |
|---|---|
| Lamine TOURE| Inventaire, configuration, menu CLI et rapports |
| Tom STAUB| Supervision, gestion des incidents et sauvegarde |
| Georges GAY| Journaux SSH, règles de détection R1/R2 et génération des alertes |

Chaque membre participe également aux tests, à l'intégration et à la documentation du projet.

## Présentation du projet

ASSR Sentinel est une application en ligne de commande (CLI) destinée à un client qui exploite un petit parc de serveurs et de postes informatiques.

Elle permet de :

- Charger et valider un inventaire de machines.
- Réaliser une supervision simulée des services (UP / DOWN / ERROR).
- Analyser des journaux SSH et détecter des comportements suspects.
- Déclencher des alertes à partir des règles R1 et R2.
- Transformer les alertes en incidents et suivre leur évolution.
- Sauvegarder les incidents dans un fichier JSON.
- Générer des rapports aux formats CSV, JSON et TXT.

Le projet fonctionne sans accès Internet et utilise uniquement les bibliothèques standard de Python.

## Prérequis

- Python 3.11 ou supérieur.
- Windows, Linux ou macOS.
- Aucune dépendance externe nécessaire.

## Installation

Cloner le dépôt GitHub :

```bash
git clone https://github.com/ZeroDayTom/Sentinel.git
cd Sentinel
```

### Environnement virtuel (facultatif)

```bash
python -m venv .venv
```

Activation sous Windows (PowerShell) :

```powershell
.venv\Scripts\Activate.ps1
```

Activation sous Linux / macOS :

```bash
source .venv/bin/activate
```

## Lancement de l'application

Depuis le dossier principal du projet :

```bash
python main.py
```

Le menu principal permettra d'accéder aux fonctionnalités suivantes :

1. Charger et valider l'inventaire.
2. Exécuter une supervision simulée.
3. Analyser les journaux SSH.
4. Consulter et gérer les incidents.
5. Exporter les rapports.
0. Quitter.

Le menu définitif dépend de l'intégration des différents modules dans main.py.

## Structure du projet

```text
Sentinel/
├── main.py                 # Menu principal de l'application (Lamine)
├── config.json             # Configuration générale (Lamine)
├── README.md               # Documentation du projet
├── LICENSE                 # Licence MIT
│
├── src/
│   ├── inventory.py        # Inventaire et validation (Lamine)
│   ├── supervision.py      # Supervision simulée (Tom)
│   ├── incidents.py        # Gestion des incidents (Tom)
│   ├── logs.py             # Analyse des journaux SSH (Georges)
│   └── rapports.py         # Génération des rapports (Lamine)
│
├── data/
│   ├── inventory.json      # Inventaire des machines
│   ├── scenarios.json      # Scénarios de supervision
│   └── auth_ssh.txt        # Journaux SSH de démonstration
│
├── tests/                  # Tests automatisés
├── out/                    # Sauvegardes et rapports générés
└── docs/                   # Documentation technique et plan de tests
```

## Configuration (config.json)

Le fichier config.json centralise les chemins des fichiers, les paramètres de détection et les options du programme.

### Chemins des fichiers

- inventory : fichier contenant les machines à surveiller.
- scenarios : fichier contenant les résultats simulés de supervision.
- logs : liste des fichiers de journaux SSH à analyser.
- incidents : emplacement du fichier JSON de sauvegarde des incidents.
- output_dir : dossier de génération des rapports.

### Règles de détection

- R1 : détecte un nombre défini d'échecs de connexion depuis une même adresse IP pendant une période donnée.
- R2 : détecte une connexion réussie après plusieurs échecs pour un même utilisateur et une même adresse IP.

Les seuils sont configurables dans config.json, sans modification du code Python.

### Année par défaut des journaux

Le paramètre default_year permet de compléter les dates des journaux SSH lorsque l'année n'est pas indiquée.

## Fonctionnalités principales

### F1 – Inventaire et configuration (Lamine)

- Chargement de l'inventaire des machines.
- Vérification des identifiants, adresses IP, environnements et ports.
- Détection et signalement des anomalies.
- Lecture de la configuration générale.

### F2 – Supervision simulée (Tom)

- Lecture des scénarios de supervision.
- Association des résultats aux machines et à leurs services.
- Gestion des trois états : UP, DOWN et ERROR.
- Calcul des statistiques par machine et du bilan global.

La supervision est simulée à partir de données JSON. Aucun contrôle réseau réel n'est effectué.

### F3 – Analyse des journaux SSH et alertes (Georges)

- Lecture et analyse des journaux SSH.
- Comptabilisation des événements et des lignes non reconnues.
- Calcul de statistiques sur les échecs de connexion.
- Détection des comportements suspects grâce aux règles R1 et R2.
- Génération d'alertes avec identifiants et descriptions.

### F4 – Gestion des incidents et sauvegarde (Tom)

- Conversion des alertes en incidents.
- Évitement des doublons.
- Attribution d'un identifiant à chaque incident.
- Gestion des statuts et de leur évolution.
- Sauvegarde et rechargement des incidents au format JSON.

Cycle de vie des incidents :

```text
OPEN → IN_PROGRESS → RESOLVED
```

Les transitions non autorisées sont refusées.

### F5 – Rapports (Lamine)

- Génération de rapports CSV.
- Export des données au format JSON.
- Création de résumés textuels.
- Présentation des résultats de supervision, des alertes et des incidents.

## Formats de données

### Inventaire

Chaque machine contient notamment :

- Un identifiant unique.
- Un nom.
- Une adresse IPv4.
- Un environnement (production ou test).
- Une liste de services TCP avec leur nom, leur port et leur délai maximal.

### Scénarios de supervision

Les scénarios sont stockés au format JSON. Chaque entrée contient une date, un identifiant de machine, un port et un statut (UP, DOWN ou ERROR).

### Journaux SSH

Les journaux sont stockés dans des fichiers texte. Ils contiennent des événements de connexions réussies et échouées.

Les lignes non reconnues sont comptabilisées afin de conserver une trace des données qui n'ont pas pu être analysées.

### Incidents

Les incidents sont enregistrés dans out/incidents.json. Ils conservent notamment leur identifiant, l'identifiant de l'alerte associée, leur statut, leurs dates de création et de modification ainsi que leur historique.

## Tests

Les tests automatisés sont réalisés avec le module standard unittest.

Pour lancer l'ensemble des tests :

```bash
python -m unittest discover -s tests -v
```

Les tests vérifient notamment :

- La validation de l'inventaire.
- Le calcul des résultats de supervision.
- La détection des alertes R1 et R2.
- La création et la mise à jour des incidents.
- La sauvegarde et le rechargement des incidents.

## Scénarios de recette

Les situations suivantes permettent de vérifier le bon fonctionnement de l'application :

- Détection d'une série d'échecs SSH dans la fenêtre temporelle R1.
- Absence d'alerte lorsque les échecs sont en dehors de cette fenêtre.
- Détection R2 après plusieurs échecs suivis d'une connexion réussie.
- Gestion d'un fichier de logs vide ou contenant des lignes malformées.
- Modification des seuils dans config.json.
- Supervision de services avec les statuts UP, DOWN et ERROR.
- Redémarrage de l'application et récupération des incidents sauvegardés.
- Gestion d'un inventaire vide.
- Gestion des fichiers manquants ou des données JSON invalides.

## Limites connues

- La supervision repose sur des scénarios simulés et ne réalise pas de vérifications réseau réelles.
- Les formats de journaux SSH non reconnus sont comptabilisés mais ne sont pas analysés.
- Les données utilisées pour les démonstrations sont fictives.

## Sécurité et éthique

- Aucun accès réseau offensif n'est effectué.
- Aucune tentative réelle d'authentification n'est réalisée.
- Les données de démonstration sont fictives.
- Aucun mot de passe ou secret réel ne doit être ajouté au dépôt.

## Utilisation de l'intelligence artificielle

L'utilisation d'outils d'intelligence artificielle générative est déclarée dans l'annexe de transparence docs/annexe_ia.md.

Cette annexe présente les outils utilisés, les types d'aide apportés et les vérifications réalisées par les membres de l'équipe.

## Licence

Ce projet est distribué sous licence MIT. Voir le fichier LICENSE.