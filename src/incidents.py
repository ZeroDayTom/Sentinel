import json
from datetime import datetime
from pathlib import Path


VALID_STATUSES = ("OPEN", "IN_PROGRESS", "RESOLVED")
ALLOWED_TRANSITIONS = {
    "OPEN": {"IN_PROGRESS"},
    "IN_PROGRESS": {"RESOLVED"},
    "RESOLVED": set(),
}


class BusinessError(Exception):
    """Erreur metier liee a une operation sur les incidents."""


def _now():
    """Retourne la date et l'heure actuelles au format ISO."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def load_incidents(path):
    """Charge les incidents ; retourne une liste vide si le fichier manque."""
    file_path = Path(path)

    if not file_path.exists():
        return []

    try:
        with file_path.open("r", encoding="utf-8") as file:
            incidents = json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Le fichier des incidents contient un JSON invalide : {exc}") from exc

    if not isinstance(incidents, list):
        raise ValueError("Le fichier des incidents doit contenir une liste JSON.")

    return incidents

def find_incident(incidents, incident_id):
    """Retourne l'incident correspondant à l'identifiant, ou lève une erreur métier."""
    incident = next(
        (item for item in incidents if item.get("id") == incident_id),
        None,
    )

    if incident is None:
        raise BusinessError(f"Incident introuvable : {incident_id}")

    return incident

def save_incidents(incidents, path):
    """Enregistre les incidents en JSON, sans ecraser le fichier en cours d'ecriture."""
    file_path = Path(path)
    file_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = file_path.with_name(file_path.name + ".tmp")

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(incidents, file, ensure_ascii=False, indent=4)

    temporary_path.replace(file_path)


def _next_incident_id(incidents):
    """Construit le prochain identifiant INC-xxxx."""
    highest_number = 0

    for incident in incidents:
        incident_id = incident.get("id", "")
        if isinstance(incident_id, str) and incident_id.startswith("INC-"):
            try:
                highest_number = max(highest_number, int(incident_id[4:]))
            except ValueError:
                continue

    return f"INC-{highest_number + 1:04d}"


def create_incidents(alerts, incidents):
    """Cree un incident par alerte inconnue ; retourne le nombre cree."""
    created_count = 0
    known_alert_ids = {
        incident.get("alert_id")
        for incident in incidents
        if isinstance(incident, dict)
    }

    for alert in alerts:
        if not isinstance(alert, dict):
            continue

        alert_id = alert.get("id")
        if not isinstance(alert_id, str) or not alert_id.strip():
            continue

        # alert_id sert de cle de deduplication : une alerte ne cree qu'un incident.
        if alert_id in known_alert_ids:
            continue

        timestamp = _now()
        incident = {
            "id": _next_incident_id(incidents),
            "alert_id": alert_id,
            "status": "OPEN",
            "created_at": timestamp,
            "updated_at": timestamp,
            "history": [
                {
                    "status": "OPEN",
                    "date": timestamp,
                }
            ],
        }

        incidents.append(incident)
        known_alert_ids.add(alert_id)
        created_count += 1

    return created_count


def change_status(incidents, incident_id, new_status):
    """Change le statut d'un incident si la transition est autorisée."""
    incident = find_incident(incidents, incident_id)

    if new_status not in VALID_STATUSES:
        raise BusinessError(f"Statut inconnu : {new_status}")

    current_status = incident.get("status")
    if new_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise BusinessError(
            f"Transition interdite : {current_status} vers {new_status}."
        )

    timestamp = _now()
    incident["status"] = new_status
    incident["updated_at"] = timestamp
    incident.setdefault("history", []).append({
        "status": new_status,
        "date": timestamp,
    })

    return incident
