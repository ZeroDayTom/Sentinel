# Documentation technique — ASSR Sentinel

## 1. Présentation

ASSR Sentinel est une application Python en ligne de commande (CLI) destinée à la supervision d'un petit parc de machines, à l'analyse de journaux SSH et au suivi d'incidents de sécurité.

Le projet est conçu pour fonctionner localement, sans accès Internet et sans dépendance Python externe. Il s'appuie sur les bibliothèques standard de Python et sur des fichiers JSON et texte.

## 2. Périmètre fonctionnel

L'application regroupe les fonctionnalités suivantes :

- chargement et validation d'un inventaire de machines ;
- supervision **simulée** de services à partir de scénarios JSON ;
- lecture et analyse de journaux SSH ;
- calcul de statistiques sur les échecs de connexion ;
- détection de comportements suspects avec les règles R1 et R2 ;
- création, déduplication, suivi et sauvegarde des incidents ;
- génération de rapports CSV, JSON et TXT.

> **Limite importante :** la supervision actuelle est simulée à partir de `data/scenarios.json`. Elle ne réalise pas de connexion réseau réelle aux machines. Le dépôt ne contient pas de module `reseau.py` dans la version analysée.

## 3. Architecture du projet

```text
Sentinel/
├── main.py
├── config.json
├── README.md
├── LICENSE
├── src/
│   ├── inventory.py
│   ├── supervision.py
│   ├── incidents.py
│   ├── logs.py
│   └── rapports.py
├── data/
│   ├── inventory.json
│   ├── inventory_LISEZMOI.txt
│   ├── scenarios.json
│   ├── auth_ssh.txt
│   └── mémo_logs.txt
├── tests/
│   ├── test_incidents.py
│   ├── test_inventory.py
│   ├── test_logs.py
│   └── test_supervision.py
├── out/
│   └── incidents.json
└── docs/
```

### Rôle des fichiers

| Fichier | Responsabilité |
|---|---|
| `main.py` | Point d'entrée, menu CLI et orchestration des modules |
| `config.json` | Chemins des fichiers, seuils R1/R2 et année par défaut des logs |
| `src/inventory.py` | Lecture JSON, validation des machines et filtrage par environnement |
| `src/supervision.py` | Chargement des scénarios, association aux services et calcul des états |
| `src/logs.py` | Lecture des logs SSH, statistiques et détection R1/R2 |
| `src/incidents.py` | Création, déduplication, changement de statut et persistance des incidents |
| `src/rapports.py` | Export CSV, JSON et TXT et construction du résumé |
| `data/` | Données de démonstration et fichiers d'entrée |
| `tests/` | Tests automatisés avec `unittest` |
| `out/` | Fichiers générés et sauvegarde des incidents |

## 4. Environnement et installation

### Prérequis

- Python 3.11 ou supérieur ;
- Windows, Linux ou macOS ;
- aucune bibliothèque tierce nécessaire.

### Récupération du projet

```bash
git clone https://github.com/ZeroDayTom/Sentinel.git
cd Sentinel
```

### Lancement

Depuis la racine du projet :

```bash
python main.py
```

Sous certains environnements, la commande peut être `python3 main.py`.

## 5. Déroulement de l'application

Au démarrage, `main.py` charge `config.json`, puis recharge les incidents enregistrés dans le chemin configuré. Si la configuration ou le fichier d'incidents contient un JSON invalide, le programme affiche une erreur et s'arrête avec un code de sortie non nul. Si le fichier d'incidents est absent, `load_incidents` retourne une liste vide.

Le menu propose les opérations suivantes :

| Choix | Opération |
|---|---|
| 1 | Charger et valider l'inventaire |
| 2 | Exécuter la supervision simulée |
| 3 | Analyser les journaux SSH, produire des alertes et créer les incidents correspondants |
| 4 | Consulter les incidents et faire évoluer leur statut |
| 5 | Exporter les rapports |
| 0 | Quitter |

Les machines, anomalies, résultats de supervision et alertes sont conservés en mémoire pendant l'exécution du menu. Les incidents sont enregistrés dans le fichier JSON configuré.

## 6. Configuration

Le fichier `config.json` fourni dans le dépôt contient :

```json
{
  "paths": {
    "inventory": "data/inventory.json",
    "scenarios": "data/scenarios.json",
    "logs": ["data/auth_ssh.txt"],
    "incidents": "out/incidents.json",
    "output_dir": "out"
  },
  "rules": {
    "R1": { "max_failures": 5, "window_minutes": 10 },
    "R2": { "min_failures": 3, "window_minutes": 10 }
  },
  "logs": {
    "default_year": 2026
  }
}
```

- `paths.inventory` : chemin de l'inventaire.
- `paths.scenarios` : chemin des scénarios de supervision.
- `paths.logs` : liste des fichiers de journaux SSH.
- `paths.incidents` : fichier de sauvegarde des incidents.
- `paths.output_dir` : dossier des rapports.
- `rules.R1.max_failures` : nombre d'échecs requis pour R1.
- `rules.R1.window_minutes` : fenêtre temporelle de R1.
- `rules.R2.min_failures` : nombre minimal d'échecs précédant une réussite pour R2.
- `rules.R2.window_minutes` : fenêtre temporelle de R2.
- `logs.default_year` : année ajoutée aux dates syslog qui ne précisent pas l'année.

Les seuils sont lus depuis la configuration ; ils ne sont pas codés en dur dans les règles de détection.

## 7. Description des modules

### 7.1 Inventaire — `src/inventory.py`

`load_config(path)` charge le fichier de configuration JSON. `load_inventory(path)` lit la liste des machines et renvoie deux listes : les machines valides et les anomalies détectées.

La validation contrôle notamment :
- la présence des champs obligatoires (`id`, `name`, `ip`, `environment`, `services`) ;
- l'unicité de l'identifiant de machine ;
- la validité de l'adresse IPv4 ;
- la présence des champs de chaque service (`name`, `port`, `timeout`) ;
- la validité du port TCP, compris entre 1 et 65535.

`filter_by_environment` permet de filtrer les machines par environnement.

### 7.2 Supervision — `src/supervision.py`

`load_scenarios(path)` charge les scénarios JSON, valide leurs champs et ignore les entrées invalides en produisant des avertissements dans les logs Python.

`run_supervision(machines, scenarios)` associe chaque scénario à une machine connue et à un service déclaré dans l'inventaire. Les scénarios qui désignent une machine ou un port inconnu sont ignorés.

Les statuts acceptés sont :
- `UP` : service déclaré disponible dans le scénario ;
- `DOWN` : service déclaré indisponible ;
- `ERROR` : erreur signalée par le scénario.

`summarize(results)` calcule les compteurs par machine et pour l'ensemble du parc.

### 7.3 Journaux SSH et détection — `src/logs.py`

`read_logs(paths, default_year)` lit un ou plusieurs fichiers de journaux SSH. Les événements reconnus sont triés chronologiquement. Les lignes non reconnues, les dates invalides et les adresses IP invalides sont comptabilisées.

Chaque événement reconnu contient notamment :
- la date ;
- le type (`FAILURE` ou `SUCCESS`) ;
- le compte utilisateur ;
- l'adresse IP ;
- le fichier source et le numéro de ligne.

`compute_stats(events)` calcule les échecs par IP et par utilisateur et renvoie les trois IP ayant le plus d'échecs.

`detect(events, rules)` applique deux règles :
- **R1** : détecte les échecs provenant d'une même IP lorsqu'ils atteignent le seuil configuré dans la fenêtre temporelle ;
- **R2** : détecte une connexion réussie après le nombre configuré d'échecs pour le même utilisateur et la même IP, dans la fenêtre prévue.

Les alertes possèdent un identifiant, une règle, une date, une IP, un utilisateur éventuel, une gravité et une description.

La fonction de détection se trouve déjà dans `src/logs.py` : aucun fichier séparé `detection.py` n'est présent dans la version analysée.

### 7.4 Gestion des incidents — `src/incidents.py`

Les alertes peuvent être transformées en incidents par `create_incidents`. L'identifiant de l'alerte (`alert_id`) sert à éviter de créer plusieurs incidents pour une même alerte déjà connue.

Les statuts possibles sont :
- `OPEN` ;
- `IN_PROGRESS` ;
- `RESOLVED`.

Le cycle autorisé est :

```text
OPEN -> IN_PROGRESS -> RESOLVED
```

Les transitions non autorisées et les identifiants d'incident inexistants déclenchent une `BusinessError`.

`save_incidents` enregistre les incidents au format JSON en passant par un fichier temporaire avant le remplacement du fichier cible. `load_incidents` recharge les incidents au démarrage.

### 7.5 Rapports — `src/rapports.py`

Le module propose :
- `export_supervision_csv` : export des résultats de supervision en CSV ;
- `export_incidents_json` : export des alertes et incidents en JSON ;
- `build_summary` : construction d'un résumé textuel comprenant les services indisponibles, les IP suspectes, les incidents non résolus et les anomalies d'inventaire ;
- `export_summary_txt` : sauvegarde du résumé au format TXT.

## 8. Formats et persistance des données

| Donnée | Format | Emplacement |
|---|---|---|
| Configuration | JSON | `config.json` |
| Inventaire | JSON | `data/inventory.json` |
| Scénarios de supervision | JSON | `data/scenarios.json` |
| Journaux SSH | Texte | `data/auth_ssh.txt` |
| Incidents persistés | JSON | `out/incidents.json` |
| Rapport de supervision | CSV | `out/supervision.csv` après export |
| Rapport alertes/incidents | JSON | `out/alertes_incidents.json` après export |
| Résumé | TXT | `out/resume.txt` après export |

## 9. Tests automatisés

Les tests utilisent le module standard `unittest`.

Commande à exécuter depuis la racine :

```bash
python -m unittest discover -s tests -v
```

Lors de l'analyse de l'archive fournie, cette commande a exécuté **20 tests : 20 réussis, 0 échec**.

Les tests présents couvrent :
- la validation de l'inventaire et les identifiants en doublon ;
- les états et les scénarios de supervision ;
- la lecture des logs SSH, les lignes non reconnues, les dates/IP invalides, les statistiques et les règles R1/R2 ;
- la stabilité des identifiants d'alertes ;
- la création, la sauvegarde, le rechargement et les transitions d'incidents.

Ce résultat correspond à l'exécution des tests présents dans l'archive analysée. Il ne signifie pas que les dix scénarios du Crash Test de la séance 3 ont tous été exécutés.

## 10. Limites et points restant à vérifier

- La supervision est simulée ; elle ne teste pas réellement les ports des machines.
- Le projet ne contient pas encore de module `reseau.py` dans l'archive analysée.
- Les dix scénarios du Crash Test doivent faire l'objet d'une recette documentée distincte.
- Les tests automatisés actuels ne couvrent pas encore explicitement tous les cas de fichiers absents, JSON invalides, saisies incorrectes et export de rapports.
- Le menu principal intercepte `FileNotFoundError` et `ValueError` pendant les opérations du menu ; les autres types d'erreurs doivent être évalués selon les scénarios de recette.

## 11. Sécurité et données de démonstration

Les journaux et adresses utilisés pour les démonstrations doivent rester fictifs ou être anonymisés. Ne pas ajouter de mots de passe, clés privées, jetons ou autres secrets au dépôt Git.

La supervision simulée et l'analyse de journaux de démonstration ne constituent pas une autorisation à tester des systèmes tiers.

## 12. Répartition des responsabilités

D'après le README du projet :
- **Lamine TOURE** : inventaire, configuration, menu CLI et rapports ;
- **Tom STAUB** : supervision, gestion des incidents et sauvegarde ;
- **Georges GAY** : journaux SSH, règles R1/R2 et génération des alertes.

Chaque membre participe également aux tests, à l'intégration et à la documentation.
