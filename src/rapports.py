import csv
import json
from pathlib import Path


def export_supervision_csv(results, output_dir):
    """Écrit le rapport de supervision en CSV et renvoie le chemin du fichier."""
    # On crée le dossier de sortie s'il n'existe pas encore
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = Path(output_dir) / "supervision.csv"

    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        # Première ligne : les titres des colonnes
        writer.writerow(["date", "machine", "service", "port", "status"])
        # Puis une ligne par service contrôlé
        for result in results:
            writer.writerow([result["date"], result["machine"], result["service"],
                             result["port"], result["status"]])

    return path


def export_incidents_json(alerts, incidents, output_dir):
    """Écrit les alertes et les incidents dans un rapport JSON et renvoie le chemin du fichier."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = Path(output_dir) / "alertes_incidents.json"

    report = {"alerts": alerts, "incidents": incidents}
    with open(path, "w", encoding="utf-8") as f:
        # default=str transforme les dates Python en texte, sinon le JSON ne sait pas les écrire
        json.dump(report, f, ensure_ascii=False, indent=4, default=str)

    return path


def build_summary(results, alerts, incidents, anomalies):
    """Construit le résumé texte : services indisponibles, IP suspectes, incidents ouverts, anomalies."""
    lines = ["===== Résumé ASSR Sentinel ====="]

    # 1. Services indisponibles : tout ce qui n'est pas UP
    down = [r for r in results if r["status"] != "UP"]
    lines.append(f"\nServices indisponibles : {len(down)}")
    for r in down:
        lines.append(f"  {r['machine']} {r['service']} (port {r['port']}) : {r['status']}")

    # 2. IP suspectes : les IP qui ont déclenché au moins une alerte (sans doublon)
    suspicious_ips = sorted({alert["ip"] for alert in alerts})
    lines.append(f"\nIP suspectes : {len(suspicious_ips)}")
    for ip in suspicious_ips:
        lines.append(f"  {ip}")

    # 3. Incidents ouverts : tous ceux qui ne sont pas encore RESOLVED
    open_incidents = [i for i in incidents if i["status"] != "RESOLVED"]
    lines.append(f"\nIncidents ouverts : {len(open_incidents)}")
    for i in open_incidents:
        lines.append(f"  {i['id']} ({i['status']}) - alerte {i['alert_id']}")

    # 4. Anomalies détectées dans l'inventaire
    lines.append(f"\nAnomalies détectées : {len(anomalies)}")
    for a in anomalies:
        lines.append(f"  ligne {a['line']} : {a['reason']}")

    return "\n".join(lines)


def export_summary_txt(text, output_dir):
    """Écrit le résumé texte dans un fichier et renvoie le chemin du fichier."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = Path(output_dir) / "resume.txt"
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path
