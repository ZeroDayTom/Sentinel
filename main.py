import sys

from src.incidents import BusinessError, change_status, create_incidents, load_incidents, save_incidents
from src.inventory import filter_by_environment, load_config, load_inventory
from src.logs import compute_stats, detect, read_logs
from src.rapports import build_summary, export_incidents_json, export_summary_txt, export_supervision_csv
from src.supervision import load_scenarios, run_supervision, summarize
from src.incidents import BusinessError, change_status, create_incidents, find_incident, load_incidents, save_incidents


def show_menu():
    print("\n===== ASSR Sentinel =====")
    print("1. Charger et valider l'inventaire")
    print("2. Exécuter une supervision simulée")
    print("3. Analyser les journaux SSH")
    print("4. Consulter et mettre à jour les incidents")
    print("5. Exporter les rapports")
    print("0. Quitter")


def menu_inventory(paths):
    """Option 1 : charge l'inventaire, affiche les machines et les anomalies."""
    machines, anomalies = load_inventory(paths["inventory"])

    if not machines:
        print("Inventaire vide : aucune machine valide.")

    # On propose de filtrer par environnement (Entrée ou « tout » = tout afficher)
    environment = input("Filtrer par environnement (production / test, Entrée ou tout pour tout afficher) : ").strip().lower()
    if environment == "prod":
        environment = "production"

    if environment in ("", "tout"):
        shown = machines
        shown_anomalies = anomalies
    elif environment in ("production", "test"):
        # Le même filtre s'applique aux machines valides et aux machines rejetées
        shown = filter_by_environment(machines, environment)
        shown_anomalies = [a for a in anomalies if a["environment"] == environment]
    else:
        print(f"Environnement inconnu : {environment}. Tout est affiché.")
        shown = machines
        shown_anomalies = anomalies

    print(f"\nMachines valides : {len(machines)} (affichées : {len(shown)})")
    for machine in shown:
        print(f"  {machine['id']}  {machine['name']}  {machine['ip']}  {machine['environment']}")

    print(f"\nAnomalies : {len(anomalies)} (affichées : {len(shown_anomalies)})")
    for anomaly in shown_anomalies:
        print(f"  ligne {anomaly['line']} : {anomaly['reason']}")

    return machines, anomalies


def menu_supervision(paths, machines):
    """Option 2 : lit les scénarios et fait le bilan des services."""
    if not machines:
        print("Aucune machine chargée : lancez d'abord l'option 1.")
        return []

    scenarios = load_scenarios(paths["scenarios"])
    results = run_supervision(machines, scenarios)
    summary = summarize(results)

    print("\nBilan par machine :")
    for machine_id, counts in summary["by_machine"].items():
        print(f"  {machine_id} : UP {counts['UP']}  DOWN {counts['DOWN']}  ERROR {counts['ERROR']}")

    total = summary["global"]
    print(f"\nBilan global : UP {total['UP']}  DOWN {total['DOWN']}  ERROR {total['ERROR']}")
    return results


def menu_logs(config, incidents):
    """Option 3 : analyse les logs SSH, crée les alertes puis les incidents."""
    paths = config["paths"]
    events, unrecognized = read_logs(paths["logs"], config["logs"]["default_year"])
    stats = compute_stats(events)
    alerts = detect(events, config["rules"])

    print(f"\nÉvénements reconnus : {len(events)}  |  lignes non reconnues : {unrecognized}")

    print("Top 3 des IP avec le plus d'échecs :")
    for item in stats["top3_ips"]:
        print(f"  {item['ip']} : {item['failures']} échecs")

    print(f"\nAlertes : {len(alerts)}")
    for alert in alerts:
        print(f"  {alert['id']}  {alert['rule']}  {alert['ip']}  {alert['description']}")

    # Chaque nouvelle alerte devient un incident, puis on sauvegarde tout de suite
    created = create_incidents(alerts, incidents)
    save_incidents(incidents, paths["incidents"])
    print(f"Nouveaux incidents créés : {created}")

    return events, alerts


def menu_incidents(incidents, paths):
    """Option 4 : liste les incidents et permet de changer leur statut."""
    if not incidents:
        print("Aucun incident pour le moment.")
        return

    print("\nIncidents :")
    for incident in incidents:
        print(f"  {incident['id']}  {incident['status']}  alerte {incident['alert_id']}  "
              f"créé le {incident['created_at']}  modifié le {incident['updated_at']}")

    incident_id = input("\nID de l'incident à modifier (ex. : INC-0001, Entrée pour revenir) : ").strip().upper()
    if not incident_id:
        return

    # Raccourci : "5" devient "INC-0005"
    if incident_id.isdigit():
        incident_id = f"INC-{int(incident_id):04d}"

    # On vérifie l'ID tout de suite, avant de demander le statut
    try:
        incident = find_incident(incidents, incident_id)
    except BusinessError as e:
        print(f"Erreur : {e}")
        return

    print(f"Statut actuel : {incident['status']}")
    new_status = input("Nouveau statut (IN_PROGRESS / RESOLVED) : ").strip().upper()

    try:
        change_status(incidents, incident_id, new_status)
        save_incidents(incidents, paths["incidents"])
        print(f"{incident_id} est maintenant {new_status}.")
    except BusinessError as e:
        print(f"Erreur : {e}")


def menu_reports(paths, results, alerts, incidents, anomalies):
    """Option 5 : exporte les rapports CSV, JSON et TXT et affiche le résumé."""
    output_dir = paths["output_dir"]

    summary_text = build_summary(results, alerts, incidents, anomalies)
    print("\n" + summary_text)

    print("\nFichiers créés :")
    print(f"  {export_supervision_csv(results, output_dir)}")
    print(f"  {export_incidents_json(alerts, incidents, output_dir)}")
    print(f"  {export_summary_txt(summary_text, output_dir)}")


def main():
    # Sans config, le programme ne peut rien faire : on s'arrête avec un code d'erreur
    try:
        config = load_config("config.json")
        incidents = load_incidents(config["paths"]["incidents"])
    except (FileNotFoundError, ValueError) as e:
        print(f"Erreur : {e}")
        sys.exit(1)

    paths = config["paths"]
    # Ce qu'on garde en mémoire entre deux options du menu
    machines = []
    anomalies = []
    results = []
    alerts = []

    while True:
        show_menu()
        choice = input("Votre choix : ").strip()

        try:
            if choice == "1":
                machines, anomalies = menu_inventory(paths)
            elif choice == "2":
                results = menu_supervision(paths, machines)
            elif choice == "3":
                events, alerts = menu_logs(config, incidents)
            elif choice == "4":
                menu_incidents(incidents, paths)
            elif choice == "5":
                menu_reports(paths, results, alerts, incidents, anomalies)
            elif choice == "0":
                print("Au revoir.")
                break
            else:
                print("Choix invalide : tapez un chiffre entre 0 et 5.")
        except FileNotFoundError as e:
            # On affiche le nom du fichier manquant dans un message clair
            if e.filename:
                print(f"Erreur : fichier introuvable : {e.filename}")
            else:
                print(f"Erreur : {e}")
        except ValueError as e:
            print(f"Erreur : {e}")


if __name__ == "__main__":
    main()
